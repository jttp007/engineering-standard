package example.langdemo;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class BoundedReaderTest {
    @Test
    void acceptsExactlyTheLimit() throws IOException {
        assertArrayEquals(new byte[] {1, 2, 3}, BoundedReader.readAtMost(new ByteArrayInputStream(new byte[] {1, 2, 3}), 3));
    }

    @Test
    void rejectsOneByteOverTheLimit() {
        assertThrows(IOException.class, () -> BoundedReader.readAtMost(new ByteArrayInputStream(new byte[4]), 3));
    }

    @Test
    void stopsReadingAnEndlessStream() {
        AtomicLong served = new AtomicLong();
        InputStream endless = new InputStream() {
            @Override
            public int read() {
                served.incrementAndGet();
                return 'x';
            }
        };
        assertThrows(IOException.class, () -> BoundedReader.readAtMost(endless, 4096));
        assertTrue(served.get() <= 4097, "read " + served.get() + " bytes");
    }
}
