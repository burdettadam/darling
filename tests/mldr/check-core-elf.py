"""Compare i386 and amd64 ELF core conversion with the baseline binary."""
import pathlib
import struct
import subprocess
import sys
import tempfile


def core(bits):
    word = 'I' if bits == 32 else 'Q'
    addr = 0x400000
    ident = b'\x7fELF' + bytes([bits // 32, 1, 1])
    ehsize, phsize = (52, 32) if bits == 32 else (64, 56)
    header = struct.pack('<16sHHI' + word * 3 + 'I6H', ident, 4, 3 if bits == 32 else 62,
                         1, 0, ehsize, 0, 0, ehsize, phsize, 2, 0, 0, 0)

    def segment(kind, offset, size):
        if bits == 32:
            return struct.pack('<8I', kind, offset, addr, 0, size, size, 6, 4)
        return struct.pack('<II6Q', kind, 6, offset, addr, 0, size, size, 4)

    def note(kind, data):
        return struct.pack('<III8s', 5, len(data), kind, b'CORE') + data + bytes(-len(data) % 4)

    notes = note(0x46494c45, struct.pack('<' + word * 2, 0, 4096))
    notes += note(1, bytes(144 if bits == 32 else 336))
    image = header + segment(4, ehsize + phsize * 2, len(notes)) + segment(1, 4096, 4096)
    return (image + notes).ljust(4096, b'\0') + bytes(range(256)) * 16


with tempfile.TemporaryDirectory() as tmp:
    root = pathlib.Path(tmp)
    src = root / 'core'
    for bits in (32, 64):
        src.write_bytes(core(bits))
        outputs = []
        for binary in sys.argv[1:]:
            dest = root / str(len(outputs))
            subprocess.run([binary, src, dest], check=True)
            outputs.append(dest.read_bytes())
        # The old converter only initialized segname[0]. Compare every
        # defined byte and independently require a fully zeroed new name.
        name = (28 if bits == 32 else 32) + 8
        assert outputs[0][name] == 0 and outputs[1][name:name + 16] == bytes(16)
        expected = outputs[0][:name] + bytes(16) + outputs[0][name + 16:]
        assert expected == outputs[1] and outputs[1].endswith(bytes(range(256)) * 16)
        print(f'ELF{bits} Mach-O output matches')
        src.write_bytes(core(bits)[:128])
        assert subprocess.run([sys.argv[2], src, dest]).returncode == 1
