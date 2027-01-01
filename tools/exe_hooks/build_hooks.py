"""Compile hooks.c into hooks.json: a flat code blob for a fixed address plus its entry points.

Only needed after changing hooks.c; patch_exe.py reads the ready hooks.json.
Needs the 32-bit MSVC compiler (Visual Studio C++ tools). No Windows SDK is required.
"""
import glob, json, os, re, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
BLOB_VA = 0x00621000      # .ua section (0x60B000) + 0x16000; the linker needs a 64 KB aligned base below it
BLOB_MAX = 0x1000

bins = sorted(glob.glob(r'C:\Program Files*\Microsoft Visual Studio\*\*\VC\Tools\MSVC\*\bin\Hostx64\x86'))
if not bins:
    sys.exit('32-bit MSVC tools not found')
BIN = bins[-1]


def run(tool, *args, cwd):
    r = subprocess.run([os.path.join(BIN, tool), '/nologo', *args], cwd=cwd, capture_output=True, text=True, errors='replace')
    if r.returncode:
        sys.exit(f'{tool} failed:\n{r.stdout}{r.stderr}')
    return r.stdout


with tempfile.TemporaryDirectory() as t:
    run('cl.exe', '/c', '/O1', '/Oi-', '/GS-', '/Zl', '/W3', '/Gd', '/arch:IA32', '/utf-8', '/Fohooks.obj',
        os.path.join(HERE, 'hooks.c'), cwd=t)
    run('link.exe', 'hooks.obj', '/NODEFAULTLIB', '/ENTRY:hooks_entry', '/SUBSYSTEM:WINDOWS', '/FIXED', '/MACHINE:X86',
        '/MERGE:.rdata=.text', '/OPT:NOREF', '/OPT:NOICF', f'/BASE:0x{BLOB_VA - 0x1000:X}', '/SAFESEH:NO',
        '/MAP:hooks.map', '/OUT:hooks.exe', cwd=t)
    exe = open(os.path.join(t, 'hooks.exe'), 'rb').read()
    mp = open(os.path.join(t, 'hooks.map'), errors='replace').read()

pe = struct.unpack_from('<I', exe, 0x3c)[0]
nsec = struct.unpack_from('<H', exe, pe + 6)[0]
so = pe + 24 + struct.unpack_from('<H', exe, pe + 20)[0]
secs = [(exe[so + i * 40:so + i * 40 + 8].rstrip(b'\0').decode(), *struct.unpack_from('<IIII', exe, so + i * 40 + 8)) for i in range(nsec)]
assert [s[0] for s in secs] == ['.text'], secs          # no data, no imports, no relocations
_, vsize, va, rsize, roff = secs[0]
assert BLOB_VA - 0x1000 + va == BLOB_VA and vsize <= BLOB_MAX, (hex(va), hex(vsize))
code = exe[roff:roff + min(vsize, rsize)].ljust(vsize, b'\0')

entries = {}
for name, addr in re.findall(r'_((?:fit|input|find|god)_\w+)\s+([0-9a-f]{8}) f', mp):
    if name not in ('fit_font', 'god_text'):
        entries[name] = int(addr, 16)

out = {'va': BLOB_VA, 'entries': entries, 'code': code.hex()}
with open(os.path.join(HERE, 'hooks.json'), 'w', encoding='utf-8', newline='\n') as f:
    json.dump(out, f, indent=1)
    f.write('\n')
print(f'hooks.json: {len(code)} bytes at 0x{BLOB_VA:X}')
for n, a in entries.items():
    print(f'  {a:08X} {n}')
