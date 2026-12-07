package example.langdemo;

import java.io.IOException;
import java.io.InputStream;

/** Reads a stream without ever holding more than {@code max} bytes. */
public final class BoundedReader {
    private BoundedReader() {}

    public static byte[] readAtMost(InputStream in, int max) throws IOException {
        // readNBytes stops after max + 1 bytes, so "exactly max" and "too large" can be told apart.
        byte[] data = in.readNBytes(Math.addExact(max, 1));
        if (data.length > max) {
            throw new IOException("input too large");
        }
        return data;
    }
}
