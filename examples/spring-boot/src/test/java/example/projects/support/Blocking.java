package example.projects.support;

import java.util.concurrent.Executor;
import java.util.concurrent.Executors;

/**
 * Runs test work that blocks (sockets, sleeps, whole HTTP calls) on its own
 * threads. CompletableFuture's default executor is the common ForkJoinPool,
 * which on Java 25 also completes the JDK HttpClient's responses: with two
 * CPUs it has one worker, so a test task sleeping there stalled the next
 * outbound call until its timeout.
 */
public final class Blocking {

    public static final Executor EXECUTOR =
            Executors.newThreadPerTaskExecutor(Thread.ofPlatform().daemon().name("test-blocking-", 0).factory());

    private Blocking() {}
}
