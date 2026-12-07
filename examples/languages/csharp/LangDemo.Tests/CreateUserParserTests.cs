using System.Text;
using System.Text.Json;
using LangDemo;
using Xunit;

namespace LangDemo.Tests;

public sealed class CreateUserParserTests
{
    private static readonly string VectorsPath =
        Path.Combine(AppContext.BaseDirectory, "..", "..", "..", "..", "..", "vectors", "create-user.json");

    public static TheoryData<string> VectorNames()
    {
        using JsonDocument doc = JsonDocument.Parse(File.ReadAllText(VectorsPath));
        var names = new TheoryData<string>();
        foreach (JsonElement v in doc.RootElement.EnumerateArray())
        {
            names.Add(v.GetProperty("name").GetString()!);
        }

        Assert.True(names.Count >= 26, "shared vectors missing");
        return names;
    }

    [Theory]
    [MemberData(nameof(VectorNames))]
    public void SharedVector(string name)
    {
        using JsonDocument doc = JsonDocument.Parse(File.ReadAllText(VectorsPath));
        JsonElement vector = doc.RootElement.EnumerateArray().Single(v => v.GetProperty("name").GetString() == name);
        ParseResult result = CreateUserParser.Parse(vector.GetProperty("input"));

        if (vector.GetProperty("ok").GetBoolean())
        {
            JsonElement want = vector.GetProperty("value");
            JsonElement displayName = want.GetProperty("displayName");
            Assert.Equal(
                new CreateUser(
                    want.GetProperty("email").GetString()!,
                    want.GetProperty("role").GetString()!,
                    displayName.ValueKind == JsonValueKind.Null ? null : displayName.GetString()),
                result.Value);
        }
        else
        {
            Assert.Null(result.Value);
            FieldError[] want = vector.GetProperty("errors").EnumerateArray()
                .Select(e => new FieldError(e.GetProperty("field").GetString()!, e.GetProperty("code").GetString()!))
                .ToArray();
            Assert.Equal(want, result.Errors);
        }
    }

    [Fact]
    public void LengthIsCountedInCodePointsNotUtf16Units()
    {
        string name = string.Concat(Enumerable.Repeat("\U0001F600", 80));
        Assert.Equal(160, name.Length);
        using JsonDocument doc = JsonDocument.Parse(JsonSerializer.Serialize(new { email = "a@b.co", displayName = name }));
        Assert.True(CreateUserParser.Parse(doc.RootElement).IsOk);
    }
}

public sealed class BoundedReaderTests
{
    private sealed class EndlessStream : Stream
    {
        public long Served { get; private set; }

        public override bool CanRead => true;
        public override bool CanSeek => false;
        public override bool CanWrite => false;
        public override long Length => throw new NotSupportedException();
        public override long Position { get => Served; set => throw new NotSupportedException(); }

        public override int Read(byte[] buffer, int offset, int count)
        {
            buffer.AsSpan(offset, count).Fill((byte)'x');
            Served += count;
            return count;
        }

        public override void Flush() { }
        public override long Seek(long offset, SeekOrigin origin) => throw new NotSupportedException();
        public override void SetLength(long value) => throw new NotSupportedException();
        public override void Write(byte[] buffer, int offset, int count) => throw new NotSupportedException();
    }

    [Fact]
    public async Task AcceptsTheLargestLimitWithoutOverflow()
    {
        using var s = new MemoryStream(Encoding.ASCII.GetBytes("12345"));
        Assert.Equal(5, (await BoundedReader.ReadAtMostAsync(s, int.MaxValue, TestContext.Current.CancellationToken)).Length);
    }

    [Fact]
    public async Task AcceptsExactlyTheLimit()
    {
        using var s = new MemoryStream(Encoding.ASCII.GetBytes("12345"));
        Assert.Equal(5, (await BoundedReader.ReadAtMostAsync(s, 5, TestContext.Current.CancellationToken)).Length);
    }

    [Fact]
    public async Task RejectsOneByteOver()
    {
        using var s = new MemoryStream(new byte[6]);
        await Assert.ThrowsAsync<InvalidDataException>(() => BoundedReader.ReadAtMostAsync(s, 5, TestContext.Current.CancellationToken));
    }

    [Fact]
    public async Task StopsReadingAnEndlessStream()
    {
        using var s = new EndlessStream();
        await Assert.ThrowsAsync<InvalidDataException>(() => BoundedReader.ReadAtMostAsync(s, 4096, TestContext.Current.CancellationToken));
        Assert.True(s.Served <= 4097, $"read {s.Served} bytes");
    }

    [Fact]
    public async Task HonorsCancellation()
    {
        using var cts = new CancellationTokenSource();
        await cts.CancelAsync();
        using var s = new EndlessStream();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => BoundedReader.ReadAtMostAsync(s, 4096, cts.Token));
    }
}
