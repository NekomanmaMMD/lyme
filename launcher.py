"""
リリックモーション ランチャー
==============================
・同じフォルダの HTML ファイルをローカルサーバーで配信
・ブラウザを自動で開く
・トレイアイコン or コンソールウィンドウで動作確認
・ウィンドウを閉じるとサーバー停止
"""

import sys
import os
import socket
import threading
import webbrowser
import time
import json
import zipfile
import tempfile
import subprocess
import shutil
import tkinter as tk
from tkinter import ttk
from http.server import HTTPServer, SimpleHTTPRequestHandler, ThreadingHTTPServer
import logging

# ── 定数 ────────────────────────────────────────────
PORT        = 8080
APP_NAME    = 'LyME v1.0'
MAIN_FILE   = 'lyric-motion-editor.html'
VERSION     = '1.0'

# ── ベースディレクトリ（exe と同じフォルダ）─────────
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ── ポート使用中チェック ──────────────────────────────
def find_free_port(start=8080, end=8099):
    for port in range(start, end):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(('127.0.0.1', port))
                return port
            except OSError:
                continue
    return None

# ── HTTPサーバー（SimpleHTTPRequestHandlerのサブクラス）──
class QuietHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=BASE_DIR, **kwargs)

    def log_message(self, format, *args):
        pass  # ログを抑制

    def end_headers(self):
        self.send_header('Access-Control-Allow-Origin', 'http://127.0.0.1:8080')
        self.send_header('Cache-Control', 'no-cache')
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', 'http://127.0.0.1:8080')
        self.send_header('Access-Control-Allow-Methods', 'POST, GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def do_GET(self):
        if self.path == '/api/progress':
            resp = json.dumps(_ffmpeg_progress).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', 'http://127.0.0.1:8080')
            self.end_headers()
            self.wfile.write(resp)
        elif self.path == '/api/get-work-dir':
            resp = json.dumps({'work_dir': _work_dir or ''}).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', 'http://127.0.0.1:8080')
            self.end_headers()
            self.wfile.write(resp)
        elif self.path == '/api/cancel':
            global _ffmpeg_cancel, _ffmpeg_proc
            _ffmpeg_cancel = True
            if _ffmpeg_proc and _ffmpeg_proc.poll() is None:
                _ffmpeg_proc.terminate()
                print('[cancel] ffmpeg terminated', flush=True)
            resp = json.dumps({'ok': True}).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', 'http://127.0.0.1:8080')
            self.end_headers()
            self.wfile.write(resp)
        else:
            super().do_GET()

    def _check_origin(self):
        """CSRF対策: localhost からのリクエストのみ許可"""
        origin  = self.headers.get('Origin', '')
        referer = self.headers.get('Referer', '')
        allowed = ('http://127.0.0.1', 'http://localhost')
        if origin and not any(origin.startswith(a) for a in allowed):
            self.send_response(403)
            self.send_header('Content-Type', 'text/plain')
            self.end_headers()
            self.wfile.write(b'Forbidden: invalid origin')
            return False
        if referer and not any(referer.startswith(a) for a in allowed):
            self.send_response(403)
            self.send_header('Content-Type', 'text/plain')
            self.end_headers()
            self.wfile.write(b'Forbidden: invalid referer')
            return False
        return True

    def do_POST(self):
        if not self._check_origin(): return
        if self.path == '/api/convert':
            self._handle_convert()
        elif self.path == '/api/convert-video':
            self._handle_convert_video()

        else:
            self.send_response(404)
            self.end_headers()

    def _handle_save_file(self):
        """指定パスにファイルを保存する"""
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length)
        content_type = self.headers.get('Content-Type', '')
        boundary = None
        for part in content_type.split(';'):
            p = part.strip()
            if p.startswith('boundary='): boundary = p[9:].strip('"').encode(); break
        if not boundary:
            self.send_response(400); self.end_headers(); return

        parts = {}
        import re as _re_sf
        for chunk in body.split(b'--' + boundary):
            if b'Content-Disposition' not in chunk: continue
            he = chunk.find(b'\r\n\r\n')
            if he < 0: continue
            hraw = chunk[:he].decode('utf-8', errors='replace')
            cbody = chunk[he+4:]
            if cbody.endswith(b'\r\n'): cbody = cbody[:-2]
            m = _re_sf.search(r'name="([^"]+)"', hraw)
            if m: parts[m.group(1)] = cbody

        save_path = parts.get('path', b'').decode('utf-8', errors='replace').strip()
        file_data  = parts.get('file')
        if not save_path or not file_data:
            self.send_response(400); self.end_headers()
            self.wfile.write(b'Missing path or file'); return

        # パストラバーサル対策: .. の混入を拒否
        if '..' in save_path.replace('\\', '/'):
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b'Invalid path')
            return
        # 許可する拡張子のみ（mp4, zip）
        ext = os.path.splitext(save_path)[1].lower()
        if ext not in ('.mp4', '.zip', '.json'):
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b'Invalid file type')
            return
        try:
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            with open(save_path, 'wb') as f: f.write(file_data)
            print(f"[save-file] Saved to: {save_path}", flush=True)
            self.send_response(200)
            self.send_header('Access-Control-Allow-Origin', 'http://127.0.0.1:8080')
            self.end_headers()
            self.wfile.write(json.dumps({'ok': True, 'path': save_path}).encode())
        except Exception as e:
            print(f"[save-file] Error: {e}", flush=True)
            self.send_response(500)
            self.end_headers()
            self.wfile.write(json.dumps({'error': str(e)}).encode())

    def _handle_convert(self):
        """PNG連番ZIP + 音声 → ffmpeg でMP4/WebMに変換"""
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length)

        # action=check: ffmpeg存在確認
        try:
            data = json.loads(body)
            if data.get('action') == 'check':
                ffmpeg_path = find_ffmpeg()
                resp = json.dumps({'ok': ffmpeg_path is not None, 'path': ffmpeg_path or ''})
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(resp.encode())
                return
        except Exception:
            pass

        # multipart/form-data パース
        content_type = self.headers.get('Content-Type', '')
        if 'multipart/form-data' not in content_type:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b'Expected multipart/form-data')
            return

        # boundary を抽出
        boundary = None
        for part in content_type.split(';'):
            part = part.strip()
            if part.startswith('boundary='):
                boundary = part[9:].strip('"').encode()
                break
        if not boundary:
            self.send_response(400)
            self.end_headers()
            return

        # パーツを分割
        parts = {}
        for chunk in body.split(b'--' + boundary):
            if b'Content-Disposition' not in chunk:
                continue
            header_end = chunk.find(b'\r\n\r\n')
            if header_end < 0:
                continue
            headers_raw = chunk[:header_end].decode('utf-8', errors='replace')
            chunk_body = chunk[header_end+4:]
            if chunk_body.endswith(b'\r\n'):
                chunk_body = chunk_body[:-2]
            # name を抽出
            name = None
            for h in headers_raw.split('\r\n'):
                if 'name=' in h:
                    import re
                    m = re.search(r'name="([^"]+)"', h)
                    if m:
                        name = m.group(1)
            if name:
                parts[name] = chunk_body

        zip_data   = parts.get('zip')
        audio_data = parts.get('audio') or None
        fps        = int(parts.get('fps', b'30'))
        crf        = int(parts.get('crf', b'23'))
        out_format = (parts.get('format', b'mp4') or b'mp4').decode()
        out_name   = (parts.get('name', b'output') or b'output').decode()
        audio_ext  = (parts.get('audio_ext', b'mp3') or b'mp3').decode()

        if not zip_data:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b'Missing zip data')
            return

        ok, result, filename = convert_zip_to_mp4(
            zip_data, audio_data, audio_ext,
            fps, crf, out_format, out_name
        )

        if ok:
            import urllib.parse
            ext = 'webm' if out_format == 'webm' else 'mp4'
            mime = 'video/webm' if out_format == 'webm' else 'video/mp4'
            safe_filename = urllib.parse.quote(filename, safe='')
            self.send_response(200)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Disposition',
                f"attachment; filename*=UTF-8''{safe_filename}")
            self.send_header('Content-Length', str(len(result)))
            self.send_header('Access-Control-Allow-Origin', 'http://127.0.0.1:8080')
            self.end_headers()
            self.wfile.write(result)
        else:
            self.send_response(500)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'error': result}).encode())

    def _handle_convert_video(self):
        """全行PNG連番ZIP + 背景動画/音声 → ffmpeg overlay → MP4"""
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length)
        content_type = self.headers.get('Content-Type', '')

        if 'multipart/form-data' not in content_type:
            self.send_response(400); self.end_headers()
            self.wfile.write(b'Expected multipart/form-data'); return

        boundary = None
        for part in content_type.split(';'):
            part = part.strip()
            if part.startswith('boundary='):
                boundary = part[9:].strip('"').encode(); break
        if not boundary:
            self.send_response(400); self.end_headers(); return

        parts = {}
        for chunk in body.split(b'--' + boundary):
            if b'Content-Disposition' not in chunk: continue
            header_end = chunk.find(b'\r\n\r\n')
            if header_end < 0: continue
            headers_raw = chunk[:header_end].decode('utf-8', errors='replace')
            chunk_body = chunk[header_end+4:]
            if chunk_body.endswith(b'\r\n'): chunk_body = chunk_body[:-2]
            name = None
            import re
            m = re.search(r'name="([^"]+)"', headers_raw)
            if m: name = m.group(1)
            if name: parts[name] = chunk_body

        zip_data           = parts.get('zip')
        bg_video_data      = parts.get('bg_video') or None
        bg_image_data      = parts.get('bg_image') or None
        audio_data         = parts.get('audio') or None
        separate_audio     = parts.get('separate_audio') or None
        bg_ext             = (parts.get('bg_ext', b'mp4') or b'mp4').decode()
        bg_image_ext       = (parts.get('bg_image_ext', b'jpg') or b'jpg').decode()
        audio_ext          = (parts.get('audio_ext', b'mp3') or b'mp3').decode()
        separate_audio_ext = (parts.get('separate_audio_ext', b'mp3') or b'mp3').decode()
        # 別途音声がある場合はそちらを優先
        if separate_audio:
            audio_data = separate_audio
            audio_ext  = separate_audio_ext
        def p_int(key, default):
            v = parts.get(key, str(default).encode())
            try: return int(v.strip()) if v else default
            except: return default
        def p_float(key, default):
            v = parts.get(key, str(default).encode())
            try: return float(v.strip()) if v else default
            except: return default
        def p_str(key, default):
            v = parts.get(key)
            try: return v.decode().strip() if v else default
            except: return default

        fps           = p_int('fps', 30)
        crf           = p_int('crf', 0)   # 0 のとき VBR 優先
        vbr           = p_str('vbr', '')  # 例: '12M' '6M'（空のときCRF）
        abr           = p_str('abr', '192k')  # 音声ビットレート
        out_format    = p_str('format', 'mp4')
        out_name      = p_str('name', 'output')
        total_dur     = p_float('total_dur', 0.0)
        out_w         = p_int('out_w', 1920)
        out_h         = p_int('out_h', 1080)

        # デバッグ：受信パラメータをログ出力
        print(f"[convert-video] fps={fps} crf={crf} vbr='{vbr}' abr='{abr}' format={out_format} out={out_w}x{out_h} "
              f"total_dur={total_dur:.2f}s "
              f"zip={len(zip_data) if zip_data else 0}bytes "
              f"bg_video={len(bg_video_data) if bg_video_data else 0}bytes "
              f"audio={len(audio_data) if audio_data else 0}bytes", flush=True)

        if not zip_data:
            self.send_response(400); self.end_headers()
            self.wfile.write(b'Missing zip data'); return

        ok, result, filename = convert_video(
            zip_data, bg_video_data, bg_ext,
            audio_data, audio_ext,
            fps, crf, out_name, total_dur,
            out_w, out_h, out_format,
            bg_image_data, bg_image_ext,
            vbr=vbr, abr=abr
        )

        if ok:
            # ファイル名をRFC5987形式でUTF-8エンコード（全角文字対応）
            import urllib.parse
            safe_filename = urllib.parse.quote(filename, safe='')
            self.send_response(200)
            mime_type = 'video/mp4'
            self.send_header('Content-Type', mime_type)
            self.send_header('Content-Disposition',
                f"attachment; filename*=UTF-8''{safe_filename}")
            self.send_header('Content-Length', str(len(result)))
            self.send_header('Access-Control-Allow-Origin', 'http://127.0.0.1:8080')
            self.end_headers()
            self.wfile.write(result)
        else:
            self.send_response(500)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'error': result}).encode())

# ── ffmpeg.exe の場所を探す ──────────────────────────
def find_ffmpeg():
    candidates = [
        os.path.join(BASE_DIR, 'ffmpeg.exe'),
        os.path.join(BASE_DIR, '..', 'ffmpeg.exe'),
        'ffmpeg',
    ]
    for c in candidates:
        try:
            result = subprocess.run([c, '-version'], capture_output=True, timeout=5)
            if result.returncode == 0:
                return c
        except Exception:
            continue
    return None

def find_ffprobe():
    """ffprobe.exe を探す（ffmpeg と同じフォルダにあることが多い）"""
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        return None
    # ffmpeg.exe → ffprobe.exe に置換
    probe = ffmpeg.replace('ffmpeg', 'ffprobe')
    if os.path.exists(probe):
        return probe
    # PATH 経由
    try:
        r = subprocess.run(['ffprobe', '-version'], capture_output=True, timeout=5)
        if r.returncode == 0:
            return 'ffprobe'
    except Exception:
        pass
    # ffprobe がなければ ffmpeg で代用（-i でコーデック情報取得）
    return ffmpeg

# ── PNG連番ZIP → MP4変換 ─────────────────────────────
def convert_zip_to_mp4(zip_data, audio_data, audio_ext, fps, crf, out_format, out_name):
    """
    zip_data: bytes (PNG連番ZIP)
    audio_data: bytes or None
    戻り値: (success, output_bytes or error_message, filename)
    """
    ffmpeg_path = find_ffmpeg()
    if not ffmpeg_path:
        return False, 'ffmpeg.exe が見つかりません。distフォルダに配置してください。', ''

    tmpdir = make_tmpdir()
    try:
        # ZIPを展開
        zip_path = os.path.join(tmpdir, 'frames.zip')
        with open(zip_path, 'wb') as f:
            f.write(zip_data)

        with zipfile.ZipFile(zip_path, 'r') as zf:
            pngs = sorted([n for n in zf.namelist() if n.lower().endswith('.png')])
            if not pngs:
                return False, 'ZIPにPNGファイルが見つかりません', ''
            # 連番ファイル名でフレームフォルダに展開
            frames_dir = os.path.join(tmpdir, 'frames')
            os.makedirs(frames_dir)
            digits = max(5, len(str(len(pngs))))
            for i, name in enumerate(pngs):
                data = zf.read(name)
                frame_name = f'frame_{str(i+1).zfill(digits)}.png'
                with open(os.path.join(frames_dir, frame_name), 'wb') as f:
                    f.write(data)

        ext = 'webm' if out_format == 'webm' else 'mp4'
        out_file = os.path.join(tmpdir, f'{out_name}.{ext}')
        input_pattern = os.path.join(frames_dir, f'frame_%0{digits}d.png')

        cmd = [ffmpeg_path, '-y', '-framerate', str(fps), '-i', input_pattern]

        # 音声
        audio_file = None
        if audio_data:
            audio_file = os.path.join(tmpdir, f'audio.{audio_ext}')
            with open(audio_file, 'wb') as f:
                f.write(audio_data)
            cmd += ['-i', audio_file]

        if out_format == 'webm':
            cmd += ['-c:v', 'libvpx-vp9', '-crf', str(crf), '-b:v', '0', '-pix_fmt', 'yuva420p']
            if audio_file:
                cmd += ['-c:a', 'libopus', '-shortest']
        else:
            cmd += ['-c:v', 'libx264', '-crf', str(crf), '-pix_fmt', 'yuv420p',
                    '-preset', 'medium', '-movflags', '+faststart']
            if audio_file:
                cmd += ['-c:a', 'aac', '-b:a', '192k', '-shortest']

        cmd.append(out_file)

        result = subprocess.run(cmd, capture_output=True, timeout=600)
        if result.returncode != 0:
            err = result.stderr.decode('utf-8', errors='replace')[-2000:]
            return False, f'ffmpegエラー:\n{err}', ''

        with open(out_file, 'rb') as f:
            out_bytes = f.read()

        return True, out_bytes, f'{out_name}.{ext}'

    except Exception as e:
        return False, str(e), ''
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

# ── PNG連番ZIP + 背景動画/音声 → MP4合成 ────────────
def build_venc_args(crf, vbr):
    """映像エンコード引数を生成（VBR優先、なければCRF）"""
    # ブロックノイズ対策:
    # - profile high / level 4.1 → 低ビットレート再生時の互換性向上
    # - bf=2 → Bフレームで圧縮効率アップ（ノイズ低減）
    # - refs=4 → 参照フレーム数増加（品質向上）
    # - subq=8, me_range=16 → 動き予測精度向上
    args = [
        '-c:v', 'libx264',
        '-pix_fmt', 'yuv420p',
        '-preset', 'medium',
        '-profile:v', 'high',
        '-level', '4.1',
        '-bf', '2',
        '-refs', '4',
    ]
    if vbr:
        args += [
            '-b:v', vbr,
            '-maxrate', vbr,
            '-bufsize', _double_bitrate(vbr),
            '-g', '90',         # キーフレーム間隔 3秒@30fps
            '-keyint_min', '30',
            '-sc_threshold', '0',  # シーンチェンジ検出を無効（安定したキーフレーム）
        ]
    else:
        crf_val = crf if crf > 0 else 23
        args += [
            '-crf', str(crf_val),
            '-g', '90',
            '-keyint_min', '30',
            '-sc_threshold', '0',
        ]
    return args

def _double_bitrate(bv):
    """bufsize = bitrate × 2"""
    import re as _re
    m = _re.match(r'(\d+(?:\.\d+)?)([KkMm]?)', bv)
    if not m: return '24M'
    n, u = float(m.group(1)), m.group(2).upper()
    return f'{int(n*2)}{u}'

def convert_video(zip_data, bg_video_data, bg_ext, audio_data, audio_ext,
                  fps, crf, out_name, total_dur, out_w=1920, out_h=1080, out_format='mp4',
                  bg_image_data=None, bg_image_ext='jpg', vbr='', abr='192k'):
    """
    zip_data: bytes (全フレームPNG連番ZIP)
    bg_video_data: bytes or None (背景動画ファイル)
    bg_ext: str (背景動画の拡張子)
    audio_data: bytes or None (音声のみの場合)
    total_dur: float (総秒数)
    out_w, out_h: 出力解像度
    """
    ffmpeg_path = find_ffmpeg()
    if not ffmpeg_path:
        return False, 'ffmpeg.exe が見つかりません', ''

    tmpdir = make_tmpdir()
    try:
        # ZIPを展開
        zip_path = os.path.join(tmpdir, 'frames.zip')
        with open(zip_path, 'wb') as f:
            f.write(zip_data)

        with zipfile.ZipFile(zip_path, 'r') as zf:
            pngs = sorted([n for n in zf.namelist() if n.lower().endswith('.png')])
            if not pngs:
                return False, 'ZIPにPNGファイルが見つかりません', ''
            frames_dir = os.path.join(tmpdir, 'frames')
            os.makedirs(frames_dir)
            digits = max(5, len(str(len(pngs))))
            for i, name in enumerate(pngs):
                data = zf.read(name)
                with open(os.path.join(frames_dir, f'frame_{str(i+1).zfill(digits)}.png'), 'wb') as f:
                    f.write(data)

        input_pattern = os.path.join(frames_dir, f'frame_%0{digits}d.png')
        out_ext  = 'mp4'
        out_file = os.path.join(tmpdir, out_name + '.' + out_ext)

        # 背景動画ファイルを保存
        bg_video_file = None
        if bg_video_data:
            bg_video_file = os.path.join(tmpdir, f'bg.{bg_ext}')
            with open(bg_video_file, 'wb') as f:
                f.write(bg_video_data)

        bg_image_file = None
        if bg_image_data and not bg_video_file:
            bg_image_file = os.path.join(tmpdir, f'bg.{bg_image_ext}')
            with open(bg_image_file, 'wb') as f:
                f.write(bg_image_data)

        # 音声ファイルを保存
        audio_file = None
        if audio_data:
            audio_file = os.path.join(tmpdir, f'audio.{audio_ext}')
            with open(audio_file, 'wb') as f:
                f.write(audio_data)

        if bg_image_file:
            # 静止画 + 透過PNG連番 + 音声 → MP4
            # -loop 1 で静止画を動画として扱い、歌詞PNG連番をoverlay
            scale_bg    = f'[0:v]scale={out_w}:{out_h}:force_original_aspect_ratio=disable,setsar=1[bg]'
            scale_lyric = f'[1:v]scale={out_w}:{out_h}:force_original_aspect_ratio=disable,format=rgba,setsar=1[lyric]'
            overlay     = '[bg][lyric]overlay=0:0[outv]'
            filter_complex = f'{scale_bg};{scale_lyric};{overlay}'
            inputs = [
                ffmpeg_path, '-y',
                '-loop', '1', '-i', bg_image_file,  # 入力0: 静止画（ループ）
                '-framerate', str(fps),
                '-i', input_pattern,                 # 入力1: 歌詞PNG連番
            ]
            if audio_file:
                inputs += ['-i', audio_file]         # 入力2: 音声
            audio_map = ['-map', '2:a', '-c:a', 'aac', '-b:a', abr, '-shortest'] if audio_file else []
            venc_args = build_venc_args(crf, vbr)
            cmd = inputs + [
                '-filter_complex', filter_complex,
                '-map', '[outv]',
            ] + audio_map + venc_args + [
                '-movflags', '+faststart',
                '-t', str(total_dur),
                out_file
            ]

        elif bg_video_file:
            # 背景動画 + 透過PNG連番を overlay 合成
            # -framerate は必ず対応する -i の直前に置く
            scale_bg    = f'[0:v]scale={out_w}:{out_h}:force_original_aspect_ratio=disable,setsar=1[bg]'
            scale_lyric = f'[1:v]scale={out_w}:{out_h}:force_original_aspect_ratio=disable,format=rgba,setsar=1[lyric]'
            overlay     = '[bg][lyric]overlay=0:0[outv]'
            filter_complex = f'{scale_bg};{scale_lyric};{overlay}'

            inputs = [
                ffmpeg_path, '-y',
                '-i', bg_video_file,              # 入力0: 背景動画（映像+音声）
                '-framerate', str(fps),
                '-i', input_pattern,              # 入力1: 歌詞PNG連番（透過）
            ]
            if audio_file:
                inputs += ['-i', audio_file]      # 入力2: 別途音声

            if audio_file:
                audio_map = ['-map', '2:a', '-c:a', 'aac', '-b:a', abr, '-shortest']
            else:
                audio_map = ['-map', '0:a?', '-c:a', 'aac', '-b:a', abr]

            venc_args = build_venc_args(crf, vbr)
            cmd = inputs + [
                '-filter_complex', filter_complex,
                '-map', '[outv]',
            ] + audio_map + venc_args + [
                '-movflags', '+faststart',
                '-t', str(total_dur),
                out_file
            ]
        else:
            # 背景なし（黒） + 音声（任意）
            cmd = [ffmpeg_path, '-y', '-framerate', str(fps), '-i', input_pattern]
            if audio_file:
                cmd += ['-i', audio_file]
            venc_args = build_venc_args(crf, vbr)
            cmd += venc_args + ['-movflags', '+faststart']
            if audio_file:
                cmd += ['-c:a', 'aac', '-b:a', abr, '-shortest']
            cmd.append(out_file)

        global _ffmpeg_progress, _ffmpeg_cancel, _ffmpeg_proc
        _ffmpeg_cancel = False
        _ffmpeg_progress = {'time_s': 0, 'total_s': total_dur, 'done': False}
        print(f"[ffmpeg cmd] {' '.join(cmd)}", flush=True)

        import re as _re
        proc = subprocess.Popen(
            cmd, stderr=subprocess.PIPE, stdout=subprocess.DEVNULL,
            text=True, encoding='utf-8', errors='replace'
        )
        _ffmpeg_proc = proc
        stderr_lines = []
        for line in proc.stderr:
            stderr_lines.append(line)
            m = _re.search(r'time=(\d+):(\d+):(\d+\.\d+)', line)
            if m:
                h,mi,s = int(m.group(1)),int(m.group(2)),float(m.group(3))
                _ffmpeg_progress['time_s'] = h*3600 + mi*60 + s
        proc.wait()
        _ffmpeg_proc = None
        _ffmpeg_progress['done'] = True
        result_returncode = proc.returncode
        result_stderr = ''.join(stderr_lines[-50:])
        print(f"[ffmpeg returncode] {result_returncode}", flush=True)
        if result_returncode != 0:
            print(f"[ffmpeg stderr] {result_stderr[-2000:]}", flush=True)
        if result_returncode != 0:
            return False, f'ffmpegエラー:\n{result_stderr}', ''

        with open(out_file, 'rb') as f:
            out_bytes = f.read()
        return True, out_bytes, out_name + '.mp4'

    except Exception as e:
        return False, str(e), ''
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

# ── 作業フォルダ（Tempの代わりに使う任意ドライブ）────
_work_dir = None  # None のとき tempfile のデフォルト（C:\Users\...\AppData\Local\Temp）

def make_tmpdir():
    """_work_dir が設定されていればそこに作業フォルダを作る"""
    if _work_dir and os.path.isdir(_work_dir):
        base = os.path.join(_work_dir, 'LyME_tmp')
        os.makedirs(base, exist_ok=True)
        import uuid
        d = os.path.join(base, uuid.uuid4().hex[:8])
        os.makedirs(d)
        return d
    return tempfile.mkdtemp()

# ── ffmpeg進捗・キャンセル共有変数 ─────────────────
_ffmpeg_progress = {'time_s': 0, 'done': False}
_ffmpeg_cancel   = False   # True でキャンセルリクエスト
_ffmpeg_proc     = None    # 現在実行中の subprocess.Popen

# ── サーバースレッド ────────────────────────────────
server_instance = None

def start_server(port):
    global server_instance
    server_instance = ThreadingHTTPServer(('127.0.0.1', port), QuietHandler)
    server_instance.serve_forever()

def stop_server():
    global server_instance
    if server_instance:
        # shutdown をバックグラウンドスレッドで実行（GUIのフリーズを防ぐ）
        t = threading.Thread(target=server_instance.shutdown, daemon=True)
        t.start()

# ── GUIウィンドウ ───────────────────────────────────
class LauncherWindow:
    def __init__(self, port):
        self.port  = port
        self.url   = f'http://127.0.0.1:{port}/{MAIN_FILE}'
        self.root  = tk.Tk()
        self.root.title(f'{APP_NAME} ランチャー')
        self.root.geometry('520x340')
        self.root.resizable(False, False)
        self.root.configure(bg='#0e0e12')

        # アイコン設定（存在する場合）
        ico_path = os.path.join(BASE_DIR, 'icon.ico')
        if os.path.exists(ico_path):
            try: self.root.iconbitmap(ico_path)
            except: pass

        self._build_ui()
        self.root.protocol('WM_DELETE_WINDOW', self.on_close)

    def _build_ui(self):
        bg = '#0e0e12'
        panel = '#16161c'
        accent = '#f4c63d'
        text_c = '#e8e8f0'
        muted  = '#84838d'

        # タイトルバー風
        header = tk.Frame(self.root, bg=panel, height=50)
        header.pack(fill='x')
        header.pack_propagate(False)

        dot = tk.Canvas(header, width=10, height=10, bg=panel, highlightthickness=0)
        dot.pack(side='left', padx=(16,6), pady=18)
        dot.create_oval(1,1,9,9, fill=accent, outline='')

        tk.Label(header, text=APP_NAME, bg=panel, fg=text_c,
                 font=('Yu Gothic UI', 13, 'bold')).pack(side='left', pady=14)
        tk.Label(header, text=f'v{VERSION}', bg=panel, fg=muted,
                 font=('Yu Gothic UI', 9)).pack(side='left', padx=6, pady=16)

        # ステータス
        body = tk.Frame(self.root, bg=bg, padx=20, pady=16)
        body.pack(fill='both', expand=True)

        self.status_label = tk.Label(body, text='🟢 サーバー起動中',
            bg=bg, fg='#4caf7d', font=('Yu Gothic UI', 11))
        self.status_label.pack(anchor='w', pady=(0,4))

        tk.Label(body, text=f'URL:  {self.url}',
            bg=bg, fg=muted, font=('Consolas', 10)).pack(anchor='w', pady=(0,14))

        tk.Label(body, text='ブラウザが開かない場合は上記URLを直接入力してください。',
            bg=bg, fg=muted, font=('Yu Gothic UI', 9),
            wraplength=380, justify='left').pack(anchor='w', pady=(0,12))

        # ボタン列
        btn_frame = tk.Frame(body, bg=bg)
        btn_frame.pack(fill='x')

        def make_btn(parent, text, cmd, primary=False):
            c = accent if primary else '#2a2a36'
            fc = '#111' if primary else text_c
            b = tk.Button(parent, text=text, command=cmd,
                bg=c, fg=fc, relief='flat', padx=14, pady=7,
                font=('Yu Gothic UI', 10, 'bold' if primary else 'normal'),
                cursor='hand2', activebackground='#ffd55a' if primary else '#3a3a48',
                activeforeground=fc, bd=0)
            b.pack(side='left', padx=(0,8))
            return b

        make_btn(btn_frame, 'ブラウザで開く', self.open_browser, primary=True)
        make_btn(btn_frame, 'LRCメーカー', self.open_lrc)
        make_btn(btn_frame, '終了', self.on_close)

        # 作業フォルダ設定
        sep = tk.Frame(body, bg='#2a2a36', height=1)
        sep.pack(fill='x', pady=(12,10))

        work_row = tk.Frame(body, bg=bg)
        work_row.pack(fill='x', pady=(0,6))
        tk.Label(work_row, text='作業フォルダ:', bg=bg, fg=muted,
                 font=('Yu Gothic UI', 9)).pack(side='left')
        self.work_dir_var = tk.StringVar(value='システム既定（C:）')
        work_label = tk.Label(work_row, textvariable=self.work_dir_var,
                              bg=bg, fg=accent, font=('Consolas', 9),
                              width=28, anchor='w')
        work_label.pack(side='left', padx=6)
        tk.Button(work_row, text='変更', command=self.pick_work_dir,
                  bg='#2a2a36', fg=text_c, relief='flat', padx=8, pady=3,
                  font=('Yu Gothic UI', 9), cursor='hand2', bd=0,
                  activebackground='#3a3a48').pack(side='left')
        tk.Button(work_row, text='リセット', command=self.reset_work_dir,
                  bg='#2a2a36', fg=muted, relief='flat', padx=8, pady=3,
                  font=('Yu Gothic UI', 9), cursor='hand2', bd=0,
                  activebackground='#3a3a48').pack(side='left', padx=(4,0))
        tk.Label(body, text='大容量ファイル変換時にCドライブの空き容量不足を防ぎます。',
                 bg=bg, fg='#4a4a56', font=('Yu Gothic UI', 8),
                 wraplength=460, justify='left').pack(anchor='w')

        # フッター
        tk.Label(body, text='このウィンドウを閉じるとサーバーが停止します。',
            bg=bg, fg='#4a4a56', font=('Yu Gothic UI', 8)).pack(side='bottom', anchor='w', pady=(8,0))

    def open_browser(self):
        webbrowser.open(self.url)

    def open_lrc(self):
        webbrowser.open(f'http://127.0.0.1:{self.port}/lrc-maker.html')

    def pick_work_dir(self):
        import tkinter.filedialog as fd
        global _work_dir
        d = fd.askdirectory(title='作業フォルダを選択してください', mustexist=True)
        if d:
            _work_dir = d
            # ラベル表示は最大30文字
            disp = d if len(d) <= 30 else '...' + d[-27:]
            self.work_dir_var.set(disp)

    def reset_work_dir(self):
        global _work_dir
        _work_dir = None
        self.work_dir_var.set('システム既定（C:）')

    def on_close(self):
        self.status_label.config(text='⏹ サーバー停止中…', fg='#e05050')
        self.root.update()
        stop_server()
        # 少し待ってからウィンドウを閉じる（フリーズ防止）
        self.root.after(500, self.root.destroy)

    def run(self):
        self.root.mainloop()

# ── エントリポイント ────────────────────────────────
def main():
    # 空きポートを探す
    port = find_free_port()
    if port is None:
        import tkinter.messagebox as mb
        mb.showerror('エラー', 'ポート 8080〜8099 が全て使用中です。\n他のアプリを終了してから再試行してください。')
        sys.exit(1)

    # サーバーをバックグラウンドスレッドで起動
    t = threading.Thread(target=start_server, args=(port,), daemon=True)
    t.start()

    # 少し待ってからブラウザを開く
    time.sleep(0.6)
    webbrowser.open(f'http://127.0.0.1:{port}/{MAIN_FILE}')

    # GUIウィンドウ表示
    win = LauncherWindow(port)
    win.run()

if __name__ == '__main__':
    main()
