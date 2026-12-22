import os
import sys
import zipfile
import urllib.request
import subprocess
import threading
from datetime import datetime
import customtkinter as ctk
from tkinter import filedialog

PLATFORM_TOOLS_URL = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"

ctk.set_appearance_mode("Light")
ctk.set_default_color_theme("green")


def app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


class NinjaADBDesk(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("NinjaADB Desk — Android Diagnostics Suite")
        self.geometry("780x560")
        self.minsize(720, 520)

        self.root_dir = app_dir()
        self.pt_dir = os.path.join(self.root_dir, "platform-tools")
        self.adb_exe = None
        self.fastboot_exe = None
        self.busy = False

        # Header
        top = ctk.CTkFrame(self, fg_color="#0F5132", corner_radius=10)
        top.pack(padx=16, pady=(14, 8), fill="x")

        ctk.CTkLabel(
            top,
            text="NinjaADB Desk",
            font=("Segoe UI", 22, "bold"),
            text_color="#FFFFFF",
        ).pack(anchor="w", padx=16, pady=(10, 0))

        ctk.CTkLabel(
            top,
            text="Authorized ADB & Fastboot Diagnostics • Auto Platform-Tools • Clean Logs",
            font=("Segoe UI", 12),
            text_color="#D1E7DD",
        ).pack(anchor="w", padx=16, pady=(0, 10))

        # Status Bar
        status_row = ctk.CTkFrame(self, fg_color="#F4F6F5", corner_radius=8)
        status_row.pack(padx=16, pady=4, fill="x")

        self.status_lbl = ctk.CTkLabel(
            status_row,
            text="Checking platform-tools...",
            font=("Consolas", 12),
            text_color="#1B4332",
        )
        self.status_lbl.pack(side="left", padx=12, pady=8)

        self.dl_btn = ctk.CTkButton(
            status_row,
            text="Download SDK Platform-Tools",
            font=("Segoe UI", 12, "bold"),
            fg_color="#198754",
            hover_color="#146C43",
            command=self.download_platform_tools_async,
        )
        self.dl_btn.pack(side="right", padx=10, pady=6)

        # Controls Grid
        grid = ctk.CTkFrame(self, fg_color="#EAF4EE", corner_radius=10)
        grid.pack(padx=16, pady=8, fill="x")

        actions = [
            ("ADB Devices", "adb", ["devices", "-l"]),
            ("Model & Brand", "adb", ["shell", "getprop", "ro.product.model"]),
            ("Android Version", "adb", ["shell", "getprop", "ro.build.version.release"]),
            ("Security Patch", "adb", ["shell", "getprop", "ro.build.version.security_patch"]),
            ("Battery Info", "adb", ["shell", "dumpsys", "battery"]),
            ("Reboot Normal", "adb", ["reboot"]),
            ("Reboot Recovery", "adb", ["reboot", "recovery"]),
            ("Reboot Bootloader", "adb", ["reboot", "bootloader"]),
            ("Fastboot Devices", "fastboot", ["devices"]),
        ]

        for i, (label, tool, args) in enumerate(actions):
            r, c = divmod(i, 3)
            btn = ctk.CTkButton(
                grid,
                text=label,
                font=("Segoe UI", 12, "bold"),
                fg_color="#157347",
                hover_color="#0F5132",
                command=lambda t=tool, a=args, l=label: self.run_cmd_async(t, a, l),
            )
            btn.grid(row=r, column=c, padx=10, pady=8, sticky="ew")

        for col in range(3):
            grid.grid_columnconfigure(col, weight=1)

        # Extra Utilities
        util_row = ctk.CTkFrame(self, fg_color="transparent")
        util_row.pack(padx=16, pady=(0, 6), fill="x")

        ctk.CTkButton(
            util_row,
            text="Install APK",
            font=("Segoe UI", 12, "bold"),
            fg_color="#2B6CB0",
            hover_color="#2C5282",
            command=self.install_apk_dialog,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            util_row,
            text="Save Log (.txt)",
            font=("Segoe UI", 12, "bold"),
            fg_color="#4A5568",
            hover_color="#2D3748",
            command=self.save_log,
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            util_row,
            text="Clear Console",
            font=("Segoe UI", 12, "bold"),
            fg_color="#718096",
            hover_color="#4A5568",
            command=lambda: self.console.delete("1.0", "end"),
        ).pack(side="right")

        # Console
        self.console = ctk.CTkTextbox(
            self,
            font=("Consolas", 12),
            fg_color="#FFFFFF",
            text_color="#102A1C",
            border_width=2,
            border_color="#157347",
        )
        self.console.pack(padx=16, pady=(2, 14), fill="both", expand=True)

        self.refresh_binaries()
        self.log(f"Folder: {self.root_dir}")

    def log(self, text):
        ts = datetime.now().strftime("%H:%M:%S")
        self.console.insert("end", f"[{ts}] {text}\n")
        self.console.see("end")

    def refresh_binaries(self):
        adb_local = os.path.join(self.pt_dir, "adb.exe")
        fb_local = os.path.join(self.pt_dir, "fastboot.exe")

        self.adb_exe = adb_local if os.path.isfile(adb_local) else None
        self.fastboot_exe = fb_local if os.path.isfile(fb_local) else None

        if self.adb_exe and self.fastboot_exe:
            self.status_lbl.configure(text="SDK Platform-Tools: Ready (Local)")
            self.dl_btn.configure(text="Re-download SDK", state="normal")
        else:
            self.status_lbl.configure(text="SDK Platform-Tools: Missing (Click Download)")
            self.dl_btn.configure(text="Download SDK Platform-Tools", state="normal")

    def download_platform_tools_async(self):
        if self.busy:
            return
        self.busy = True
        self.dl_btn.configure(state="disabled", text="Downloading...")
        self.log("Downloading official Google SDK Platform-Tools...")
        threading.Thread(target=self._download_and_extract, daemon=True).start()

    def _download_and_extract(self):
        zip_path = os.path.join(self.root_dir, "platform-tools-latest.zip")
        try:
            urllib.request.urlretrieve(PLATFORM_TOOLS_URL, zip_path)
            self.after(0, self.log, "Extracting platform-tools...")
            with zipfile.ZipFile(zip_path, "r") as zf:
                zf.extractall(self.root_dir)
            if os.path.exists(zip_path):
                os.remove(zip_path)
            self.after(0, self.log, "Platform-Tools installed successfully.")
        except Exception as e:
            self.after(0, self.log, f"Download/Extract failed: {e}")
        finally:
            self.busy = False
            self.after(0, self.refresh_binaries)

    def run_cmd_async(self, tool, args, label):
        if self.busy:
            self.log("Busy — wait for current task to finish.")
            return
        exe = self.adb_exe if tool == "adb" else self.fastboot_exe
        if not exe:
            self.log(f"{tool.upper()} not found. Click 'Download SDK Platform-Tools' first.")
            return
        self.busy = True
        self.log(f"Running: {label}")
        threading.Thread(target=self._exec, args=([exe] + args,), daemon=True).start()

    def _exec(self, cmd):
        try:
            flags = 0x08000000 if os.name == "nt" else 0
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,
                creationflags=flags,
            )
            out = (proc.stdout or proc.stderr or "No output.").strip()
            self.after(0, self.log, out)
        except Exception as e:
            self.after(0, self.log, f"Command error: {e}")
        finally:
            self.busy = False

    def install_apk_dialog(self):
        apk_path = filedialog.askopenfilename(
            title="Select APK File",
            filetypes=[("Android Package", "*.apk")],
        )
        if apk_path:
            self.run_cmd_async("adb", ["install", "-r", apk_path], f"Install APK: {os.path.basename(apk_path)}")

    def save_log(self):
        content = self.console.get("1.0", "end").strip()
        if not content:
            return
        out_path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            initialfile=f"ninja_adb_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            filetypes=[("Text Files", "*.txt")],
        )
        if out_path:
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(content + "\n")
            self.log(f"Log saved: {out_path}")


if __name__ == "__main__":
    app = NinjaADBDesk()
    app.mainloop()
    
