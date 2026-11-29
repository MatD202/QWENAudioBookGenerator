"""Read GGUF metadata only; useful for checking model provenance."""
import struct
import sys


def metadata(path):
    with open(path, "rb") as stream:
        def unpack(fmt):
            return struct.unpack("<" + fmt, stream.read(struct.calcsize("<" + fmt)))[0]

        def string():
            return stream.read(unpack("Q")).decode("utf-8")

        def value(kind):
            if kind == 8:
                return string()
            if kind == 9:
                subtype, size = unpack("I"), unpack("Q")
                for _ in range(size):
                    value(subtype)
                return f"array[{size}]"
            return unpack({0: "B", 1: "b", 2: "H", 3: "h", 4: "I", 5: "i", 6: "f", 7: "?", 10: "Q", 11: "q", 12: "d"}[kind])

        if stream.read(4) != b"GGUF":
            raise ValueError("Not a GGUF model")
        unpack("I")
        unpack("Q")
        count = unpack("Q")
        result = {}
        for _ in range(count):
            key = string()
            result[key] = value(unpack("I"))
        return result


if __name__ == "__main__":
    for key, item in metadata(sys.argv[1]).items():
        if not key.startswith("tokenizer."):
            print(key, "=", item)
