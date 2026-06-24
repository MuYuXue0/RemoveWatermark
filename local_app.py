"""Chinese local batch UI backend powered by the installed IOPaint CLI."""
from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import subprocess
import sys
import tempfile
import zipfile
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse

from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parent
MAX_BODY_BYTES = 250 * 1024 * 1024


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def log_message(self, format, *args):
        print("[web] " + format % args)

    def send_json(self, status: int, body: dict):
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if urlparse(self.path).path == "/":
            self.path = "/index.html"
        return super().do_GET()

    def do_POST(self):
        if urlparse(self.path).path != "/api/batch":
            return self.send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_BODY_BYTES:
                raise ValueError("图片总大小必须在 250MB 以内")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            archive = process_batch(payload)
        except ValueError as exc:
            return self.send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except RuntimeError as exc:
            return self.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": str(exc)})
        except Exception as exc:  # Keep the browser message useful without crashing the server.
            return self.send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"处理失败：{exc}"})

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/zip")
        self.send_header("Content-Disposition", 'attachment; filename="iopaint-results.zip"')
        self.send_header("Content-Length", str(len(archive)))
        self.end_headers()
        self.wfile.write(archive)


def decode_data_url(value: str) -> bytes:
    if not isinstance(value, str) or "," not in value:
        raise ValueError("上传数据格式不正确")
    try:
        return base64.b64decode(value.split(",", 1)[1], validate=True)
    except Exception as exc:
        raise ValueError("有图片无法读取") from exc


def process_batch(payload: dict) -> bytes:
    files = payload.get("files")
    masks = payload.get("masks")
    if not isinstance(files, list) or not files:
        raise ValueError("请至少上传一张图片")
    if not isinstance(masks, list) or len(masks) != len(files):
        raise ValueError("每张图片都需要对应的遮罩")
    if len(files) > 100:
        raise ValueError("一次最多处理 100 张图片")

    with tempfile.TemporaryDirectory(prefix="iopaint-batch-") as temporary:
        work = Path(temporary)
        inputs, masks_dir, outputs = work / "input", work / "masks", work / "output"
        inputs.mkdir(); masks_dir.mkdir(); outputs.mkdir()
        used_names: set[str] = set()

        for index, item in enumerate(files, start=1):
            raw_name = Path(str(item.get("name", "image.png"))).name
            suffix = Path(raw_name).suffix.lower()
            if suffix not in {".jpg", ".jpeg", ".png", ".webp"}:
                raise ValueError("只支持 JPG、PNG 和 WebP 图片")
            stem = Path(raw_name).stem or f"image-{index}"
            name = f"{stem}{suffix}"
            while name.lower() in used_names:
                name = f"{stem}-{index}{suffix}"
            used_names.add(name.lower())
            path = inputs / name
            path.write_bytes(decode_data_url(item.get("data", "")))
            try:
                with Image.open(path) as source:
                    image_width, image_height = ImageOps.exif_transpose(source).size
                mask_image = Image.open(BytesIO(decode_data_url(masks[index - 1].get("data", "")))).convert("L")
                mask_image = mask_image.resize((image_width, image_height), Image.Resampling.NEAREST)
                mask_image.save(masks_dir / name, quality=100)
            except Exception as exc:
                raise ValueError(f"遮罩无法应用到图片：{name}") from exc

        executable = Path(sys.executable).parent / "iopaint.exe"
        if not executable.exists():
            raise RuntimeError("未找到 IOPaint。请关闭窗口后重新双击启动文件完成初始化。")
        command = [str(executable), "run", "--image", str(inputs), "--mask", str(masks_dir), "--output", str(outputs)]
        completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
        if completed.returncode != 0:
            detail = (completed.stderr or completed.stdout or "未知错误").strip()[-1200:]
            raise RuntimeError(f"IOPaint 处理失败：{detail}")

        produced = [path for path in outputs.rglob("*") if path.is_file()]
        if not produced:
            raise RuntimeError("IOPaint 没有生成输出图片")
        archive = BytesIO()
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as output_zip:
            for path in produced:
                output_zip.write(path, path.relative_to(outputs))
        return archive.getvalue()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Chinese local UI running at http://127.0.0.1:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
