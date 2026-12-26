"""靜態檔伺服器：每次都向伺服器驗證（no-cache），並關閉目錄列表。"""
import io
import os
import re
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer


class Handler(SimpleHTTPRequestHandler):
    def end_headers(self):
        # no-cache = 可以快取，但每次要先驗證（304 很便宜），所以新版 index.html / sw.js 立即生效
        self.send_header("Cache-Control", "no-cache")
        # 頁面索引（只含 slug、標題、分類）允許其他網站讀取，供連結選單使用
        if self.path.split("?")[0].endswith("/index.json"):
            self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()

    def send_head(self):
        # iOS Safari 播影片一定要分段（Range），標準函式庫不支援，這裡只處理 .mp4 的單一區段
        path = self.translate_path(self.path)
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if not (path.endswith(".mp4") and os.path.isfile(path) and m and any(m.groups())):
            return super().send_head()
        size = os.path.getsize(path)
        first, last = m.groups()
        if first:
            start, end = int(first), min(int(last or size - 1), size - 1)
        else:  # bytes=-N：最後 N 位元組
            start, end = max(size - int(last), 0), size - 1
        if start > end:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return None
        with open(path, "rb") as f:
            f.seek(start)
            body = f.read(end - start + 1)
        self.send_response(206)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        return io.BytesIO(body)

    def list_directory(self, path):
        self.send_error(404, "Not Found")
        return None


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
