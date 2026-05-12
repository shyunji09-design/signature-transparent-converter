"""
서명 투명배경 변환기
JPG/PNG → 투명 PNG  |  customtkinter + tkinterdnd2
"""
import os
import re
import threading
from tkinter import filedialog
import tkinter as tk

import customtkinter as ctk
from tkinterdnd2 import TkinterDnD, DND_FILES
from PIL import Image, ImageEnhance, ImageTk
import numpy as np

ctk.set_appearance_mode("light")

# ── 색상 팔레트 ───────────────────────────────────────────────────────────────
BG          = "#F8F9FA"
CARD        = "#FFFFFF"
BORDER      = "#E5E7EB"
TEXT        = "#1F2937"
TEXT_SUB    = "#6B7280"
TEXT_MUTED  = "#9CA3AF"
ACCENT      = "#2563EB"
ACCENT_LT   = "#EFF6FF"
ACCENT_MID  = "#DBEAFE"
SUCCESS     = "#15803D"
SUCCESS_BD  = "#BBF7D0"
ERROR       = "#B91C1C"
ERROR_BD    = "#FECACA"
DROP_BG     = "#EFF6FF"
DROP_BD     = "#93C5FD"
DROP_HOVER  = "#DBEAFE"
INFO_BG     = "#F0F9FF"
INFO_BD     = "#BAE6FD"
INFO_TEXT   = "#0369A1"

FONT        = "Malgun Gothic"

SIZE_OPTIONS = {
    "300 × 150 px": (300, 150),
    "400 × 200 px": (400, 200),
    "500 × 250 px": (500, 250),
    "600 × 300 px": (600, 300),
}


# ── 이미지 처리 ───────────────────────────────────────────────────────────────

def process_signature(img: Image.Image, threshold: int,
                       target_size: tuple, padding: int = 18) -> Image.Image:
    img = ImageEnhance.Sharpness(img).enhance(2.2)
    img = ImageEnhance.Contrast(img).enhance(1.6)
    rgba = img.convert("RGBA")
    data = np.array(rgba, dtype=np.float32)
    r, g, b = data[:, :, 0], data[:, :, 1], data[:, :, 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    margin = 35
    alpha = np.zeros(lum.shape, dtype=np.float32)
    alpha[lum < threshold - margin] = 255
    blend = (lum >= threshold - margin) & (lum < threshold)
    alpha[blend] = (threshold - lum[blend]) / margin * 255
    out = np.array(rgba)
    out[:, :, 3] = alpha.clip(0, 255).astype(np.uint8)
    result = Image.fromarray(out, "RGBA")
    bbox = result.getbbox()
    if bbox:
        result = result.crop(bbox)
    max_w, max_h = target_size[0] - padding * 2, target_size[1] - padding * 2
    w, h = result.size
    scale = min(max_w / w, max_h / h)
    nw, nh = int(w * scale), int(h * scale)
    result = result.resize((nw, nh), Image.LANCZOS)
    canvas = Image.new("RGBA", target_size, (0, 0, 0, 0))
    canvas.paste(result, ((target_size[0] - nw) // 2, (target_size[1] - nh) // 2), result)
    return canvas


def make_thumb(img: Image.Image, size=(80, 48)) -> ImageTk.PhotoImage:
    """투명 영역을 체크무늬로 시각화한 썸네일"""
    sq = 7
    checker = Image.new("RGB", size, (255, 255, 255))
    for y in range(0, size[1], sq):
        for x in range(0, size[0], sq):
            if (x // sq + y // sq) % 2 == 0:
                for py in range(y, min(y + sq, size[1])):
                    for px in range(x, min(x + sq, size[0])):
                        checker.putpixel((px, py), (200, 200, 200))
    base = checker.convert("RGBA")
    thumb = img.copy().convert("RGBA")
    thumb.thumbnail(size, Image.LANCZOS)
    ox = (size[0] - thumb.width) // 2
    oy = (size[1] - thumb.height) // 2
    base.paste(thumb, (ox, oy), thumb)
    return ImageTk.PhotoImage(base.convert("RGB"))


# ── 앱 ───────────────────────────────────────────────────────────────────────

class App(ctk.CTk, TkinterDnD.DnDWrapper):
    """customtkinter + tkinterdnd2 통합 메인 윈도우"""

    def __init__(self):
        super().__init__()
        self.TkdndVersion = TkinterDnD._require(self)

        self.title("서명 투명배경 변환기")
        self.geometry("740x730")
        self.minsize(660, 580)
        self.configure(fg_color=BG)
        self.resizable(True, True)

        self._thumb_refs: list = []
        self._result_rows: list = []
        self.custom_save_dir: str = ""
        self.last_out_dir: str = ""

        self._build_ui()

    # ─────────────────────────────────────────── UI 생성 ─────────────────────

    def _build_ui(self):
        # 세로 스크롤 가능한 최상위 컨테이너
        self._main = tk.Frame(self, bg=BG)
        self._main.pack(fill="both", expand=True)

        self._build_header(self._main)
        self._build_drop_zone(self._main)
        self._build_settings(self._main)
        self._build_results(self._main)
        self._build_status_bar()

    # ── 헤더 ─────────────────────────────────────────────────────────────────

    def _build_header(self, parent):
        f = tk.Frame(parent, bg=BG)
        f.pack(fill="x", padx=28, pady=(22, 14))

        tk.Label(f, text="서명 투명배경 변환기",
                 bg=BG, fg=TEXT,
                 font=(FONT, 36, "bold")).pack(side="left")

        pill = tk.Label(f, text="  JPG / PNG → 투명 PNG  ",
                        bg=ACCENT_LT, fg=ACCENT,
                        font=(FONT, 18), pady=6)
        pill.pack(side="left", padx=(12, 0))

    # ── 드롭 존 ───────────────────────────────────────────────────────────────

    def _build_drop_zone(self, parent):
        # CTkFrame: 둥근 테두리 시각 효과
        self._drop_card = ctk.CTkFrame(parent,
                                        fg_color=DROP_BG,
                                        border_color=DROP_BD, border_width=2,
                                        corner_radius=14)
        self._drop_card.pack(fill="x", padx=28, pady=(0, 10))

        # tk.Frame: DnD 이벤트의 실제 타깃 (CTkFrame 내부)
        self._dz = tk.Frame(self._drop_card, bg=DROP_BG, cursor="hand2")
        self._dz.pack(fill="both", expand=True, padx=2, pady=2)

        tk.Label(self._dz, text="⬆",
                 bg=DROP_BG, fg=ACCENT,
                 font=("Segoe UI Emoji", 60)).pack(pady=(24, 0))

        self._dz_title = tk.Label(self._dz,
                                   text="파일을 여기에 드래그하거나 클릭해서 선택하세요",
                                   bg=DROP_BG, fg=TEXT,
                                   font=(FONT, 22, "bold"))
        self._dz_title.pack(pady=(12, 6))

        tk.Label(self._dz,
                 text="JPG, PNG 지원  ·  여러 파일 동시 변환 가능",
                 bg=DROP_BG, fg=TEXT_SUB,
                 font=(FONT, 18)).pack(pady=(0, 24))

        # DnD + 클릭 바인딩 (모든 자식 포함)
        targets = [self._dz] + list(self._dz.winfo_children())
        for w in targets:
            try:
                w.drop_target_register(DND_FILES)
                w.dnd_bind("<<Drop>>",      self._on_drop)
                w.dnd_bind("<<DragEnter>>", lambda e: self._dz_highlight(True))
                w.dnd_bind("<<DragLeave>>", lambda e: self._dz_highlight(False))
            except Exception:
                pass
            w.bind("<Button-1>", lambda e: self._on_click_select())

    def _dz_highlight(self, on: bool):
        col = DROP_HOVER if on else DROP_BG
        self._drop_card.configure(fg_color=col)
        self._dz.configure(bg=col)
        for w in self._dz.winfo_children():
            try:
                w.configure(bg=col)
            except Exception:
                pass

    # ── 설정 카드 ─────────────────────────────────────────────────────────────

    def _build_settings(self, parent):
        card = ctk.CTkFrame(parent,
                             fg_color=CARD,
                             border_color=BORDER, border_width=1,
                             corner_radius=12)
        card.pack(fill="x", padx=28, pady=(0, 10))

        inner = tk.Frame(card, bg=CARD)
        inner.pack(fill="x", padx=18, pady=(14, 12))

        # 섹션 제목
        tk.Label(inner, text="변환 설정",
                 bg=CARD, fg=TEXT,
                 font=(FONT, 22, "bold")).pack(anchor="w", pady=(0, 16))

        # ── 행 1: 배경 임계값 + 출력 크기
        row1 = tk.Frame(inner, bg=CARD)
        row1.pack(fill="x", pady=(0, 10))

        tk.Label(row1, text="배경 임계값",
                 bg=CARD, fg=TEXT_SUB,
                 font=(FONT, 18), width=8, anchor="w").pack(side="left")

        self.threshold_var = tk.IntVar(value=210)
        ctk.CTkSlider(row1, from_=140, to=254,
                       variable=self.threshold_var,
                       command=lambda v: self._on_threshold(int(v)),
                       width=200, height=24,
                       button_color=ACCENT,
                       button_hover_color="#1D4ED8",
                       progress_color=ACCENT,
                       fg_color=BORDER).pack(side="left", padx=(8, 12))

        self._thr_pill = tk.Label(row1, text="210",
                                   bg=ACCENT_LT, fg=ACCENT,
                                   font=(FONT, 18, "bold"),
                                   width=4, pady=4)
        self._thr_pill.pack(side="left", padx=(0, 28))

        tk.Label(row1, text="출력 크기",
                 bg=CARD, fg=TEXT_SUB,
                 font=(FONT, 18)).pack(side="left", padx=(0, 10))

        self.size_var = tk.StringVar(value="400 × 200 px")
        ctk.CTkComboBox(row1,
                         variable=self.size_var,
                         values=list(SIZE_OPTIONS.keys()),
                         width=210, height=44,
                         button_color=ACCENT,
                         border_color=BORDER,
                         dropdown_hover_color=ACCENT_LT,
                         font=(FONT, 18)).pack(side="left")

        # ── 임계값 힌트 박스
        hint_wrap = tk.Frame(inner, bg=INFO_BG,
                              highlightbackground=INFO_BD, highlightthickness=1)
        hint_wrap.pack(fill="x", pady=(6, 10))

        hint_inner = tk.Frame(hint_wrap, bg=INFO_BG)
        hint_inner.pack(fill="x", padx=10, pady=7)

        tk.Label(hint_inner, text="ℹ",
                 bg=INFO_BG, fg=INFO_TEXT,
                 font=("Segoe UI Emoji", 20)).pack(side="left", padx=(0, 10), anchor="n")

        self._hint_lbl = tk.Label(hint_inner,
                                   text="이 밝기보다 밝은 픽셀을 배경으로 처리합니다."
                                        "  일반 서명에 적합한 기본값입니다.",
                                   bg=INFO_BG, fg=INFO_TEXT,
                                   font=(FONT, 16), anchor="w", justify="left")
        self._hint_lbl.pack(side="left", fill="x", expand=True)

        # 구분선
        tk.Frame(inner, bg=BORDER, height=1).pack(fill="x", pady=(0, 10))

        # ── 행 2: 저장 위치
        row2 = tk.Frame(inner, bg=CARD)
        row2.pack(fill="x")

        tk.Label(row2, text="저장 위치",
                 bg=CARD, fg=TEXT_SUB,
                 font=(FONT, 18), width=8, anchor="w").pack(side="left")

        self.save_mode = tk.StringVar(value="same")

        tk.Radiobutton(row2, text="원본 파일과 같은 폴더",
                       variable=self.save_mode, value="same",
                       bg=CARD, fg=TEXT,
                       activebackground=CARD, selectcolor=CARD,
                       font=(FONT, 18),
                       command=self._on_save_mode).pack(side="left", padx=(0, 14))

        tk.Radiobutton(row2, text="다른 위치 선택",
                       variable=self.save_mode, value="custom",
                       bg=CARD, fg=TEXT,
                       activebackground=CARD, selectcolor=CARD,
                       font=(FONT, 18),
                       command=self._on_save_mode).pack(side="left", padx=(0, 10))

        self._browse_btn = ctk.CTkButton(row2, text="📁  폴더 선택",
                                          width=160, height=44,
                                          font=(FONT, 16),
                                          fg_color=ACCENT_LT, text_color=ACCENT,
                                          hover_color=ACCENT_MID,
                                          corner_radius=8, border_width=0,
                                          state="disabled",
                                          command=self._browse_folder)
        self._browse_btn.pack(side="left", padx=(0, 12))

        self._path_lbl = tk.Label(row2, text="원본 파일 위치에 저장됩니다",
                                   bg=CARD, fg=TEXT_MUTED,
                                   font=(FONT, 16), anchor="w")
        self._path_lbl.pack(side="left", fill="x", expand=True)

    # ── 결과 영역 ─────────────────────────────────────────────────────────────

    def _build_results(self, parent):
        # 헤더 행
        hdr = tk.Frame(parent, bg=BG)
        hdr.pack(fill="x", padx=28, pady=(2, 6))

        tk.Label(hdr, text="변환 결과",
                 bg=BG, fg=TEXT,
                 font=(FONT, 22, "bold")).pack(side="left")

        self._count_pill = tk.Label(hdr, text="",
                                     bg=ACCENT_LT, fg=ACCENT,
                                     font=(FONT, 16), padx=10, pady=3)

        # 구분선
        tk.Frame(parent, bg=BORDER, height=1).pack(fill="x", padx=28, pady=(0, 4))

        # 스크롤 가능한 결과 목록
        self._scroll = ctk.CTkScrollableFrame(parent,
                                               fg_color=BG,
                                               scrollbar_button_color=BORDER,
                                               scrollbar_button_hover_color="#D1D5DB",
                                               corner_radius=0)
        self._scroll.pack(fill="both", expand=True, padx=28, pady=(0, 0))

        # 빈 상태 (empty state)
        self._empty = tk.Frame(self._scroll, bg=BG)
        self._empty.pack(fill="both", expand=True, pady=36)

        tk.Label(self._empty, text="📋",
                 bg=BG, fg=TEXT_MUTED,
                 font=("Segoe UI Emoji", 60)).pack()
        tk.Label(self._empty, text="변환된 파일이 여기에 표시됩니다",
                 bg=BG, fg=TEXT_MUTED,
                 font=(FONT, 22)).pack(pady=(14, 6))
        tk.Label(self._empty, text="위의 영역에 파일을 드래그하거나 클릭해서 선택하세요",
                 bg=BG, fg=TEXT_MUTED,
                 font=(FONT, 18)).pack()

    # ── 상태바 ───────────────────────────────────────────────────────────────

    def _build_status_bar(self):
        self._statusbar = tk.Label(self, text="  파일을 드래그하거나 클릭해서 변환을 시작하세요",
                                    bg="#E9ECEF", fg=TEXT_SUB,
                                    font=(FONT, 16), anchor="w")
        self._statusbar.pack(fill="x", side="bottom", ipady=8)

    # ─────────────────────────────────── 파일 드롭/선택 처리 ─────────────────

    def _on_click_select(self):
        paths = filedialog.askopenfilenames(
            title="서명 이미지 파일 선택",
            filetypes=[("이미지 파일", "*.jpg *.jpeg *.png *.JPG *.JPEG *.PNG")]
        )
        if paths:
            self._handle_files(list(paths))

    def _on_drop(self, event):
        self._dz_highlight(False)
        matches = re.findall(r'\{([^}]+)\}|(\S+)', event.data)
        paths = [a or b for a, b in matches]
        images = [p for p in paths
                   if os.path.isfile(p)
                   and os.path.splitext(p)[1].lower() in {".jpg", ".jpeg", ".png"}]
        if not images:
            self._set_status("JPG 또는 PNG 파일을 드래그해주세요.", error=True)
            return
        self._handle_files(images)

    def _handle_files(self, paths: list):
        if self.save_mode.get() == "custom" and not self.custom_save_dir:
            self._set_status("저장 폴더를 먼저 선택해주세요.", error=True)
            return
        for p in paths:
            self._start_conversion(p)

    # ─────────────────────────────────────────── 이미지 변환 처리 ────────────

    def _start_conversion(self, path: str):
        if self._empty.winfo_ismapped():
            self._empty.pack_forget()

        row = ResultRow(self._scroll, path, self)
        self._result_rows.append(row)
        self._refresh_count()

        threading.Thread(target=self._worker, args=(path, row), daemon=True).start()

    def _worker(self, path: str, row: "ResultRow"):
        try:
            img = Image.open(path)
            threshold = self.threshold_var.get()
            target_size = SIZE_OPTIONS[self.size_var.get()]
            result = process_signature(img, threshold, target_size)

            stem = os.path.splitext(os.path.basename(path))[0]
            out_dir = (self.custom_save_dir
                       if self.save_mode.get() == "custom"
                       else os.path.dirname(path))
            out_path = os.path.join(out_dir, stem + "_투명.png")
            result.save(out_path, "PNG")
            self.last_out_dir = out_dir

            t_orig   = make_thumb(img.convert("RGBA"))
            t_result = make_thumb(result)
            self._thumb_refs.extend([t_orig, t_result])

            self.after(0, lambda: self._on_done(row, t_orig, t_result, out_path, True))
        except Exception as e:
            self.after(0, lambda: self._on_done(row, None, None, str(e), False))

    # ─────────────────────────────────────── 결과 테이블 업데이트 ────────────

    def _on_done(self, row: "ResultRow", t_orig, t_result, out_path: str, ok: bool):
        if ok:
            row.set_success(t_orig, t_result, out_path)
        else:
            row.set_error(out_path)
        self._refresh_count()
        n = len(self._result_rows)
        self._set_status(f"✓  {n}개 파일 처리됨  ·  저장 위치: {self.last_out_dir or '—'}")

    def _refresh_count(self):
        n = len(self._result_rows)
        if n > 0:
            self._count_pill.configure(text=f"  {n}개  ")
            if not self._count_pill.winfo_ismapped():
                self._count_pill.pack(side="left", padx=(8, 0))

    # ─────────────────────────────────────────── 파일/폴더 열기 ──────────────

    def open_file(self, path: str):
        try:
            os.startfile(path)
        except Exception:
            pass

    def open_folder(self, path: str):
        try:
            target = os.path.dirname(path) if os.path.isfile(path) else path
            os.startfile(target)
        except Exception:
            pass

    # ─────────────────────────────────────────── 설정 처리 ───────────────────

    def _on_threshold(self, v: int):
        self._thr_pill.configure(text=str(v))
        if v < 180:
            msg = (f"낮은 값 ({v})  —  배경을 적게 제거합니다. "
                   "서명 주변에 흰 테두리가 남을 수 있어요.")
        elif v < 225:
            msg = f"값 {v}  —  일반 서명에 적합한 기본 범위입니다."
        else:
            msg = (f"높은 값 ({v})  —  배경을 많이 제거합니다. "
                   "흐린 서명 선까지 사라질 수 있어요.")
        self._hint_lbl.configure(text=msg)

    def _on_save_mode(self):
        if self.save_mode.get() == "custom":
            self._browse_btn.configure(state="normal",
                                        fg_color=ACCENT_LT, text_color=ACCENT)
        else:
            self._browse_btn.configure(state="disabled",
                                        fg_color="#F3F4F6", text_color=TEXT_MUTED)
            self._path_lbl.configure(text="원본 파일 위치에 저장됩니다", fg=TEXT_MUTED)

    def _browse_folder(self):
        path = filedialog.askdirectory(title="저장할 폴더를 선택하세요")
        if path:
            self.custom_save_dir = path
            display = ("…" + path[-44:]) if len(path) > 46 else path
            self._path_lbl.configure(text=display, fg=TEXT)

    def _set_status(self, msg: str, error: bool = False):
        self._statusbar.configure(text="  " + msg,
                                   fg=ERROR if error else TEXT_SUB)


# ── 결과 행 컴포넌트 ──────────────────────────────────────────────────────────

class ResultRow:
    """결과 목록의 단일 행 (카드 형태)"""

    def __init__(self, parent, path: str, app: App):
        self._app = app
        self._out_path = ""

        # 카드 프레임
        self.frame = ctk.CTkFrame(parent,
                                   fg_color=CARD,
                                   border_color=BORDER, border_width=1,
                                   corner_radius=10)
        self.frame.pack(fill="x", pady=(0, 6))

        body = tk.Frame(self.frame, bg=CARD)
        body.pack(fill="x", padx=14, pady=10)

        # ── 썸네일 (원본 → 결과)
        thumb_block = tk.Frame(body, bg=CARD)
        thumb_block.pack(side="left")

        self._orig_lbl = tk.Label(thumb_block, bg="#F3F4F6",
                                   width=80, height=48)
        self._orig_lbl.pack(side="left")

        tk.Label(thumb_block, text="→",
                 bg=CARD, fg=TEXT_MUTED,
                 font=(FONT, 26)).pack(side="left", padx=12)

        self._res_lbl = tk.Label(thumb_block, bg="#F3F4F6",
                                  width=80, height=48)
        self._res_lbl.pack(side="left")

        # ── 파일 정보 (파일명 + 상태)
        info = tk.Frame(body, bg=CARD)
        info.pack(side="left", fill="x", expand=True, padx=(16, 8))

        tk.Label(info, text=os.path.basename(path),
                 bg=CARD, fg=TEXT,
                 font=(FONT, 20, "bold"), anchor="w").pack(anchor="w")

        self._status_lbl = tk.Label(info, text="⏳  변환 중…",
                                     bg=CARD, fg=TEXT_MUTED,
                                     font=(FONT, 16), anchor="w")
        self._status_lbl.pack(anchor="w", pady=(6, 0))

        # ── 액션 버튼
        btn_col = tk.Frame(body, bg=CARD)
        btn_col.pack(side="right")

        self._open_btn = ctk.CTkButton(btn_col, text="파일 열기",
                                        width=130, height=44,
                                        font=(FONT, 16),
                                        fg_color=ACCENT_LT, text_color=ACCENT,
                                        hover_color=ACCENT_MID,
                                        corner_radius=8, border_width=0,
                                        state="disabled",
                                        command=self._open_file)
        self._open_btn.pack(pady=(0, 8))

        self._folder_btn = ctk.CTkButton(btn_col, text="폴더 열기",
                                          width=130, height=44,
                                          font=(FONT, 16),
                                          fg_color="#F3F4F6", text_color=TEXT_SUB,
                                          hover_color=BORDER,
                                          corner_radius=8, border_width=0,
                                          state="disabled",
                                          command=self._open_folder)
        self._folder_btn.pack()

    # ── 상태 업데이트 ─────────────────────────────────────────────────────────

    def set_success(self, t_orig, t_result, out_path: str):
        self._out_path = out_path
        if t_orig:
            self._orig_lbl.configure(image=t_orig)
        if t_result:
            self._res_lbl.configure(image=t_result)

        fname = os.path.basename(out_path)
        self._status_lbl.configure(
            text=f"✓  저장됨  ›  {fname}",
            fg=SUCCESS
        )
        self.frame.configure(border_color=SUCCESS_BD)
        self._open_btn.configure(state="normal")
        self._folder_btn.configure(state="normal")

    def set_error(self, msg: str):
        self._status_lbl.configure(text=f"✗  오류: {msg}", fg=ERROR)
        self.frame.configure(border_color=ERROR_BD)

    # ── 파일/폴더 열기 ────────────────────────────────────────────────────────

    def _open_file(self):
        self._app.open_file(self._out_path)

    def _open_folder(self):
        self._app.open_folder(self._out_path)


# ── 엔트리포인트 ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    App().mainloop()
