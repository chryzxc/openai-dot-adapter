"""Local review helper. Only the result goes to stdout; never log input."""
import base64
import io
import os
import secrets
import subprocess
import sys


def review(data):
    # stdin is untrusted request data, never a source of consent.
    windows = sys.platform == 'win32'
    devices = ('CONIN$', 'CONOUT$') if windows else ('/dev/tty', '/dev/tty')
    with open(devices[0], 'r') as reader, open(devices[1], 'w') as writer:
        if not reader.isatty() or not writer.isatty():
            return 'denied'
        if not windows and os.tcgetpgrp(reader.fileno()) != os.getpgrp():
            return 'denied'
        text = ''.join(c if c.isprintable() or c == '\n' else ascii(c)
                       for c in data.decode('ascii'))
        code = secrets.token_hex(3)
        print('\nDot review:', text, sep='\n', file=writer)
        print(f'Type {code} to allow once, or Enter to deny: ', end='',
              file=writer, flush=True)
        return 'approved' if reader.readline() == code + '\n' else 'denied'


def preview(image):
    import tkinter as tk
    from PIL import ImageTk

    root = tk.Tk()
    root.title('Share with the persistent Dot conversation?')
    thumb = image.copy()
    thumb.thumbnail((min(850, root.winfo_screenwidth() * 3 // 4),
                     min(600, root.winfo_screenheight() * 2 // 3)))
    photo = ImageTk.PhotoImage(thumb)
    tk.Label(root, image=photo).pack()
    choice = 'denied'

    def choose(value):
        nonlocal choice
        choice = value
        root.destroy()

    root.bind('<Escape>', lambda event: root.destroy())
    for label, value in [('Reject', 'denied'), ('OCR only', 'ocr'), ('Send pixels', 'encode')]:
        tk.Button(root, text=label, command=lambda v=value: choose(v)).pack(side='left')
    root.mainloop()
    return choice


def process(mode, data):
    if mode == 'review':
        return review(data)
    from PIL import Image, ImageOps

    with Image.open(io.BytesIO(data), formats=('PNG', 'JPEG')) as source:
        if (max(source.size) > 16000 or source.width * source.height > 24000000
                or getattr(source, 'n_frames', 1) != 1):
            raise ValueError('Unsupported dimensions or frame count')
        image = ImageOps.exif_transpose(source).convert('RGBA')
        image.info.clear()
    if mode == 'image':
        decision = preview(image)
        if decision != 'encode':
            return decision
    buf = io.BytesIO()
    image.save(buf, 'PNG')
    if mode == 'ocr':
        return subprocess.run(['tesseract', 'stdin', 'stdout'], input=buf.getvalue(),
                              capture_output=True, timeout=90, check=True).stdout.decode()
    if mode not in ('image', 'encode') or buf.tell() > 8000000:
        raise ValueError('Invalid mode or oversized PNG')
    return 'png:' + base64.b64encode(buf.getvalue()).decode('ascii')


if __name__ == '__main__':
    try:
        sys.stdout.buffer.write(process(sys.argv[1], sys.stdin.buffer.read()).encode())
    except Exception:
        sys.exit(1)
