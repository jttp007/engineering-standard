package example.projects.web;

import example.projects.rates.UpstreamException;
import example.projects.rates.UpstreamTimeoutException;
import jakarta.servlet.http.HttpServletRequest;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Collectors;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.context.request.ServletWebRequest;
import org.springframework.web.context.request.WebRequest;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;
import tools.jackson.core.JacksonException;
import tools.jackson.databind.DatabindException;
import tools.jackson.databind.exc.UnrecognizedPropertyException;

/**
 * Turns every error into problem details. Spring's own messages are dropped:
 * some quote the request (a type mismatch quotes the value, a media type
 * error quotes the header), so the client gets a status, a title, a request
 * ID, and JSON Pointer field errors with fixed messages.
 */
@RestControllerAdvice
class ProblemHandler extends ResponseEntityExceptionHandler {

    private static final Logger log = LoggerFactory.getLogger(ProblemHandler.class);

    private static HttpServletRequest servletRequest(WebRequest request) {
        return ((ServletWebRequest) request).getRequest();
    }

    private static ResponseEntity<Object> problem(HttpStatusCode status, ProblemDetail body) {
        return ResponseEntity.status(status).contentType(MediaType.APPLICATION_PROBLEM_JSON).body(body);
    }

    /**
     * Every response built by the base class passes through here. The body
     * Spring offers is dropped: for a type mismatch it is a ProblemDetail
     * whose detail quotes the rejected value.
     */
    @Override
    protected ResponseEntity<Object> handleExceptionInternal(Exception ex, Object body, HttpHeaders headers,
            HttpStatusCode status, WebRequest request) {
        return ResponseEntity.status(status).headers(headers).contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(Problems.of(status, servletRequest(request)));
    }

    @Override
    protected ResponseEntity<Object> handleMethodArgumentNotValid(MethodArgumentNotValidException ex,
            HttpHeaders headers, HttpStatusCode status, WebRequest request) {
        List<Problems.FieldError> errors = ex.getFieldErrors().stream()
                .map(e -> new Problems.FieldError(Problems.pointer(e.getField()), e.getDefaultMessage()))
                .sorted(Comparator.comparing(Problems.FieldError::pointer).thenComparing(Problems.FieldError::detail))
                .collect(Collectors.toList());
        return problem(HttpStatus.UNPROCESSABLE_CONTENT,
                Problems.of(HttpStatus.UNPROCESSABLE_CONTENT, servletRequest(request), errors));
    }

    @Override
    protected ResponseEntity<Object> handleHttpMessageNotReadable(HttpMessageNotReadableException ex,
            HttpHeaders headers, HttpStatusCode status, WebRequest request) {
        HttpServletRequest servlet = servletRequest(request);
        for (Throwable cause = ex; cause != null; cause = cause.getCause()) {
            if (cause instanceof RequestBodyLimit.BodyTooLargeException) {
                return problem(HttpStatus.CONTENT_TOO_LARGE, Problems.of(HttpStatus.CONTENT_TOO_LARGE, servlet));
            }
        }
        // A well-formed body with a field of the wrong type, or a property the
        // schema does not have, is a 422 that points at the field. Anything
        // else (syntax, trailing data, duplicate names, no object) is a 400.
        if (ex.getCause() instanceof DatabindException bind && !bind.getPath().isEmpty()) {
            String pointer = bind.getPath().stream()
                    .map(ref -> ref.getPropertyName() != null
                            ? Problems.pointer(ref.getPropertyName())
                            : "/" + ref.getIndex())
                    .collect(Collectors.joining());
            String detail = bind instanceof UnrecognizedPropertyException ? "is not allowed" : "has the wrong type";
            return problem(HttpStatus.UNPROCESSABLE_CONTENT, Problems.of(HttpStatus.UNPROCESSABLE_CONTENT, servlet,
                    List.of(new Problems.FieldError(pointer, detail))));
        }
        if (ex.getCause() != null && !(ex.getCause() instanceof JacksonException)) {
            log.warn("could not read request body: {}", ex.getCause().getClass().getName());
        }
        return problem(HttpStatus.BAD_REQUEST, Problems.of(HttpStatus.BAD_REQUEST, servlet));
    }

    @ExceptionHandler(ProjectsController.NotFoundException.class)
    ResponseEntity<Object> notFound(HttpServletRequest request) {
        return problem(HttpStatus.NOT_FOUND, Problems.of(HttpStatus.NOT_FOUND, request));
    }

    @ExceptionHandler(ProjectsController.InvalidQueryException.class)
    ResponseEntity<Object> invalidQuery(ProjectsController.InvalidQueryException ex, HttpServletRequest request) {
        return problem(HttpStatus.UNPROCESSABLE_CONTENT, Problems.of(HttpStatus.UNPROCESSABLE_CONTENT, request, ex.errors));
    }

    @ExceptionHandler(UpstreamTimeoutException.class)
    ResponseEntity<Object> upstreamTimeout(HttpServletRequest request) {
        log.warn("upstream timeout");
        return problem(HttpStatus.GATEWAY_TIMEOUT, Problems.of(HttpStatus.GATEWAY_TIMEOUT, request));
    }

    /** Logged for operators; the client gets no upstream detail. */
    @ExceptionHandler(UpstreamException.class)
    ResponseEntity<Object> upstreamFailed(UpstreamException ex, HttpServletRequest request) {
        log.warn("upstream error: {}", ex.getMessage());
        return problem(HttpStatus.BAD_GATEWAY, Problems.of(HttpStatus.BAD_GATEWAY, request));
    }

    /** Anything else: the detail goes to the log, the client gets a bare 500. */
    @ExceptionHandler(Exception.class)
    ResponseEntity<Object> unexpected(Exception ex, HttpServletRequest request) {
        log.error("unhandled error", ex);
        return problem(HttpStatus.INTERNAL_SERVER_ERROR, Problems.of(HttpStatus.INTERNAL_SERVER_ERROR, request));
    }
}
