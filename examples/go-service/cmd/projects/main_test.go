package main

import (
	"bufio"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"strings"
	"sync"
	"syscall"
	"testing"
	"time"

	"example.com/engineering-standard/go-service/internal/auth"
	"example.com/engineering-standard/go-service/internal/projects"
)

// The test binary doubles as the service: started with this variable set,
// it runs main's run function instead of the tests.
const runMainVar = "PROJECTS_TEST_RUN_MAIN"

func TestMain(m *testing.M) {
	if os.Getenv(runMainVar) == "1" {
		os.Exit(run(context.Background(), os.Getenv, os.Stdout, func() *projects.Store { return projects.NewStore(10) }))
	}
	os.Exit(m.Run())
}

const token = "process-test-token-0123456789abcdef"

type process struct {
	cmd  *exec.Cmd
	addr string
	mu   sync.Mutex
	logs []map[string]any
	done chan struct{}
}

func (p *process) messages() []string {
	p.mu.Lock()
	defer p.mu.Unlock()
	var out []string
	for _, e := range p.logs {
		out = append(out, e["msg"].(string))
	}
	return out
}

// startProcess runs the service as a child process and waits for it to
// listen (or to exit, when the configuration is invalid).
func startProcess(t *testing.T, env ...string) *process {
	t.Helper()
	cmd := exec.Command(os.Args[0])
	cmd.Env = append(os.Environ(), append([]string{runMainVar + "=1"}, env...)...)
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		t.Fatal(err)
	}
	cmd.Stderr = os.Stderr
	if err := cmd.Start(); err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = cmd.Process.Kill() })
	p := &process{cmd: cmd, done: make(chan struct{})}
	listening := make(chan string, 1)
	go func() {
		defer close(p.done)
		sc := bufio.NewScanner(stdout)
		for sc.Scan() {
			var entry map[string]any
			if err := json.Unmarshal(sc.Bytes(), &entry); err != nil {
				t.Errorf("log line is not JSON: %q", sc.Text())
				continue
			}
			p.mu.Lock()
			p.logs = append(p.logs, entry)
			p.mu.Unlock()
			if entry["msg"] == "listening" {
				listening <- entry["addr"].(string)
			}
		}
	}()
	select {
	case p.addr = <-listening:
	case <-p.done:
	case <-time.After(10 * time.Second):
		t.Fatal("the service did not start")
	}
	return p
}

// wait returns the exit code once stdout is closed and the process ended.
func (p *process) wait(t *testing.T, limit time.Duration) int {
	t.Helper()
	exited := make(chan error, 1)
	go func() {
		<-p.done
		exited <- p.cmd.Wait()
	}()
	select {
	case <-exited:
		return p.cmd.ProcessState.ExitCode()
	case <-time.After(limit):
		t.Fatalf("still running after %v", limit)
		return -1
	}
}

func TestSIGTERMFinishesTheInFlightRequestAndExits(t *testing.T) {
	t.Parallel()
	upstreamEntered := make(chan struct{}, 1)
	upstream := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		upstreamEntered <- struct{}{}
		time.Sleep(500 * time.Millisecond)
		_, _ = io.WriteString(w, `{"rate":2}`)
	}))
	defer upstream.Close()
	p := startProcess(t, "PORT=0", "RATES_URL="+upstream.URL,
		"API_TOKENS=tenant-a:alice:"+auth.HashToken(token), "SHUTDOWN_GRACE_MS=10000")

	client := &http.Client{Timeout: 10 * time.Second}
	type result struct {
		resp *http.Response
		body string
		err  error
	}
	request := func(method, path, body string) result {
		req, _ := http.NewRequest(method, "http://"+p.addr+path, strings.NewReader(body))
		req.Header.Set("Authorization", "Bearer "+token)
		req.Header.Set("Content-Type", "application/json")
		resp, err := client.Do(req)
		if err != nil {
			return result{err: err}
		}
		defer resp.Body.Close()
		data, err := io.ReadAll(resp.Body)
		return result{resp, string(data), err}
	}
	created := request(http.MethodPost, "/projects", `{"name":"Apollo","budgetCents":100}`)
	if created.err != nil || created.resp.StatusCode != http.StatusCreated {
		t.Fatalf("create: %+v", created)
	}

	inFlight := make(chan result, 1)
	go func() {
		inFlight <- request(http.MethodGet, created.resp.Header.Get("Location")+"/budget?currency=EUR", "")
	}()
	<-upstreamEntered
	if err := p.cmd.Process.Signal(syscall.SIGTERM); err != nil {
		t.Fatal(err)
	}
	got := <-inFlight
	if got.err != nil || got.resp.StatusCode != http.StatusOK ||
		got.body != "{\"currency\":\"EUR\",\"amountMinor\":200}\n" || !got.resp.Close {
		t.Fatalf("in-flight request: %+v", got)
	}
	if code := p.wait(t, 5*time.Second); code != 0 {
		t.Fatalf("exit code %d", code)
	}
	// The in-flight request is logged after "shutting down", and the process
	// says it stopped without forcing anything.
	if msgs := strings.Join(p.messages(), ","); msgs != "listening,request,shutting down,request,stopped" {
		t.Fatalf("log messages: %s", msgs)
	}
	p.mu.Lock()
	defer p.mu.Unlock()
	if last := p.logs[len(p.logs)-1]; last["forced"] != false {
		t.Fatalf("last log entry: %v", last)
	}
}

func TestInvalidConfigurationExitsWithCode1AndNoValues(t *testing.T) {
	t.Parallel()
	p := startProcess(t, "PORT=http", "RATES_URL=https://u:SECRET@rates.example", "API_TOKENS=SECRET")
	if code := p.wait(t, 5*time.Second); code != 1 {
		t.Fatalf("exit code %d", code)
	}
	p.mu.Lock()
	defer p.mu.Unlock()
	if len(p.logs) != 1 {
		t.Fatalf("logs = %v", p.logs)
	}
	entry := p.logs[0]
	if entry["level"] != "ERROR" || entry["msg"] != "invalid configuration" ||
		fmt.Sprint(entry["variables"]) != "[API_TOKENS PORT RATES_URL]" {
		t.Fatalf("log = %v", entry)
	}
	if raw, _ := json.Marshal(entry); strings.Contains(string(raw), "SECRET") {
		t.Fatalf("log shows a value: %s", raw)
	}
}

// lockedBuffer collects run's log output in the same process.
type lockedBuffer struct {
	mu  sync.Mutex
	buf strings.Builder
}

func (b *lockedBuffer) Write(p []byte) (int, error) {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.buf.Write(p)
}

func (b *lockedBuffer) String() string {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.buf.String()
}

func (b *lockedBuffer) waitFor(t *testing.T, text string) string {
	t.Helper()
	deadline := time.Now().Add(5 * time.Second)
	for !strings.Contains(b.String(), text) {
		if time.Now().After(deadline) {
			t.Fatalf("no %q in the logs:\n%s", text, b.String())
		}
		time.Sleep(5 * time.Millisecond)
	}
	return b.String()
}

// Cancelling run's context is what SIGTERM does. The store must stay open
// while a request is in flight and be closed once the server has drained.
func TestTheStoreClosesOnlyAfterTheDrain(t *testing.T) {
	t.Parallel()
	entered, release := make(chan struct{}), make(chan struct{})
	var releaseOnce sync.Once
	unblock := func() { releaseOnce.Do(func() { close(release) }) }
	upstream := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		close(entered)
		<-release
		_, _ = io.WriteString(w, `{"rate":2}`)
	}))
	defer upstream.Close()
	defer unblock() // runs first, so a failed test does not leave the upstream blocked
	env := map[string]string{"PORT": "0", "RATES_URL": upstream.URL, "API_TOKENS": "tenant-a:alice:" + auth.HashToken(token)}
	store := projects.NewStore(10)
	project, err := store.Create(projects.Identity{TenantID: "tenant-a", UserID: "alice"}, "Apollo", 100)
	if err != nil {
		t.Fatal(err)
	}
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	var logs lockedBuffer
	exit := make(chan int, 1)
	go func() {
		exit <- run(ctx, func(k string) string { return env[k] }, &logs, func() *projects.Store { return store })
	}()
	logs.waitFor(t, `"msg":"listening"`)
	var addr string
	for line := range strings.SplitSeq(logs.String(), "\n") {
		var entry map[string]any
		if json.Unmarshal([]byte(line), &entry) == nil && entry["msg"] == "listening" {
			addr = entry["addr"].(string)
		}
	}

	status := make(chan int, 1)
	go func() {
		req, _ := http.NewRequest(http.MethodGet, "http://"+addr+"/projects/"+project.ID+"/budget?currency=EUR", nil)
		req.Header.Set("Authorization", "Bearer "+token)
		resp, err := http.DefaultClient.Do(req)
		if err != nil {
			t.Error(err)
			status <- 0
			return
		}
		resp.Body.Close()
		status <- resp.StatusCode
	}()
	<-entered
	cancel()
	logs.waitFor(t, `"msg":"shutting down"`)
	time.Sleep(50 * time.Millisecond)
	if store.Closed() {
		t.Fatal("the store closed while a request was in flight")
	}
	unblock()
	if got := <-status; got != http.StatusOK {
		t.Fatalf("in-flight request: %d", got)
	}
	select {
	case code := <-exit:
		if code != 0 {
			t.Fatalf("run returned %d", code)
		}
	case <-time.After(5 * time.Second):
		t.Fatal("run did not return")
	}
	if !store.Closed() {
		t.Fatal("the store was not closed")
	}
}
