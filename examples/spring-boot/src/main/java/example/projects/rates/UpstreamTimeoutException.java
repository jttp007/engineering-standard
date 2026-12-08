package example.projects.rates;

/** The rate service did not answer within the deadline: a 504. */
public class UpstreamTimeoutException extends RuntimeException {
    public UpstreamTimeoutException(Throwable cause) {
        super("upstream did not answer in time", cause);
    }
}
