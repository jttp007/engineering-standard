namespace LangDemo;

public static class BoundedReader
{
    /// <summary>Read at most <paramref name="max"/> bytes or throw. Never buffers an unbounded stream.</summary>
    public static async Task<byte[]> ReadAtMostAsync(Stream stream, int max, CancellationToken cancellationToken)
    {
        ArgumentNullException.ThrowIfNull(stream);
        ArgumentOutOfRangeException.ThrowIfNegative(max);
        using var buffer = new MemoryStream();
        // Widen before adding one: max + 1 overflows when max is int.MaxValue.
        byte[] chunk = new byte[(int)Math.Min(8192L, (long)max + 1)];
        while (true)
        {
            int read = await stream.ReadAsync(chunk.AsMemory(), cancellationToken).ConfigureAwait(false);
            if (read == 0)
            {
                return buffer.ToArray();
            }

            if (buffer.Length + read > max)
            {
                throw new InvalidDataException("input too large");
            }

            buffer.Write(chunk, 0, read);
        }
    }
}
