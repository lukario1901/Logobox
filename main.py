# src/main.py
import os
import json
import logging
import threading
import requests
import webbrowser
from datetime import datetime
from pathlib import Path
import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox, filedialog, simpledialog
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.enums import TA_LEFT

# ----------------- PATHS -----------------
BASE = Path(__file__).parent.parent.resolve()
DATA_DIR = BASE / "data"
ASSETS_DIR = BASE / "assets"
UPDATES_DIR = BASE / "updates"

DATA_DIR.mkdir(exist_ok=True)
ASSETS_DIR.mkdir(exist_ok=True)
UPDATES_DIR.mkdir(exist_ok=True)

CONFIG_PATH = DATA_DIR / "config.json"
STUDENTS_PATH = DATA_DIR / "students.json"

# ----------------- LOGGING -----------------
logging.basicConfig(filename=str(BASE / "app.log"), level=logging.INFO,
                    format="%(asctime)s %(levelname)s: %(message)s")

# ----------------- JSON helpers -----------------
def safe_load(path, default):
    p = Path(path)
    if not p.exists():
        p.write_text(json.dumps(default, ensure_ascii=False, indent=2), encoding="utf-8")
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        logging.exception(f"Failed to load {p}")
        return default

def safe_save(path, data):
    p = Path(path)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

# ----------------- load data -----------------
config = safe_load(CONFIG_PATH, {"app_name":"Logobox", "version":"1.0.0", "update_check_url":""})
students = safe_load(STUDENTS_PATH, [])

# ----------------- Update check (GitHub Releases) -----------------
def check_for_updates_manual(show_result=True):
    url = config.get("update_check_url","").strip()
    if not url:
        if show_result:
            messagebox.showinfo("Update", "Kein Update-URL konfiguriert.")
        return False
    try:
        r = requests.get(url, timeout=8, headers={"Accept":"application/vnd.github.v3+json"})
        if not r.ok:
            if show_result:
                messagebox.showinfo("Update", "Update-Check fehlgeschlagen (GitHub).")
            return False
        data = r.json()
        latest_tag = data.get("tag_name") or data.get("name") or ""
        assets = data.get("assets", [])
        latest_version = latest_tag.strip().lstrip("v")
        local_version = config.get("version","0.0.0")
        if latest_version and latest_version != local_version:
            # find installer asset (exe or zip)
            installer = None
            for a in assets:
                name = a.get("name","").lower()
                if name.endswith(".exe") or name.endswith(".zip") or name.endswith(".msi"):
                    installer = a
                    break
            if show_result:
                if installer:
                    if messagebox.askyesno("Update gefunden", f"Neue Version {latest_version} verfügbar. Jetzt herunterladen?"):
                        download_url = installer.get("browser_download_url")
                        download_and_offer_install(download_url, installer.get("name"))
                else:
                    messagebox.showinfo("Update", f"Version {latest_version} verfügbar, aber kein Installer gefunden.")
            return True
        else:
            if show_result:
                messagebox.showinfo("Update", "Die App ist aktuell.")
            return False
    except Exception as e:
        logging.exception("update check failed")
        if show_result:
            messagebox.showinfo("Update", "Update-Check fehlgeschlagen (kein Internet?).")
        return False

def download_and_offer_install(url, filename=None):
    try:
        r = requests.get(url, stream=True, timeout=30)
        if not r.ok:
            messagebox.showerror("Download-Fehler", "Konnte Update nicht herunterladen.")
            return
        if not filename:
            filename = url.split("/")[-1]
        out = UPDATES_DIR / filename
        with open(out, "wb") as f:
            for chunk in r.iter_content(1024*1024):
                if chunk:
                    f.write(chunk)
        messagebox.showinfo("Download", f"Update heruntergeladen: {out}\nBitte Installer manuell starten.")
        webbrowser.open(str(UPDATES_DIR))
    except Exception as e:
        logging.exception("download failed")
        messagebox.showerror("Download-Fehler", f"Fehler: {e}")

# ----------------- PDF export -----------------
def save_pdf(text, student_name):
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    default = f"Arbeitsblatt_{student_name}_{stamp}.pdf"
    path = filedialog.asksaveasfilename(defaultextension=".pdf", initialfile=default, filetypes=[("PDF","*.pdf")])
    if not path:
        return
    try:
        styles = getSampleStyleSheet()
        body_style = ParagraphStyle('Body', parent=styles['Normal'], fontSize=12, leading=16, alignment=TA_LEFT)
        title_style = ParagraphStyle('Title', parent=styles['Heading1'], fontSize=18, leading=22, spaceAfter=12)
        doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=2*cm, rightMargin=2*cm, topMargin=2.5*cm, bottomMargin=2.5*cm)
        story = [Paragraph(f"Arbeitsblatt für {student_name}", title_style), Spacer(1,6)]
        for line in text.splitlines():
            if line.strip()=="":
                story.append(Spacer(1,6))
            else:
                story.append(Paragraph(line, body_style))
        doc.build(story)
        messagebox.showinfo("PDF", f"PDF gespeichert: {path}")
    except Exception as e:
        logging.exception("pdf failed")
        messagebox.showerror("PDF-Fehler", str(e))

# ----------------- GUI -----------------
ctk.set_appearance_mode("System")
ctk.set_default_color_theme("dark-blue")
app = ctk.CTk()
app.geometry("1000x700")
app.title(config.get("app_name","Logobox"))

# left: students list
left = ctk.CTkFrame(app, width=300)
left.pack(side="left", fill="y", padx=10, pady=10)
lb = tk.Listbox(left, width=40, height=30)
lb.pack(padx=6, pady=6)

def refresh_list():
    lb.delete(0,"end")
    for i,s in enumerate(students):
        lb.insert("end", f"{i+1}. {s.get('name','')} | Age: {s.get('age','?')}")

refresh_list()
selected_idx = None

def on_select(evt):
    global selected_idx
    sel = lb.curselection()
    if not sel:
        selected_idx=None
        return
    selected_idx = sel[0]
lb.bind("<<ListboxSelect>>", on_select)

def add_student():
    name = simpledialog.askstring("New student", "Name:")
    if not name:
        return
    try:
        age = int(simpledialog.askstring("Age", "Alter:") or 0)
    except:
        age = 0
    students.append({"name":name,"age":age,"interests":"","weaknesses":"","difficulty":"mittel","progress":[]})
    safe_save(STUDENTS_PATH, students)
    refresh_list()

def edit_student():
    global selected_idx
    if selected_idx is None:
        messagebox.showwarning("Fehler","Wähle einen Schüler aus.")
        return
    s = students[selected_idx]
    name = simpledialog.askstring("Edit", "Name:", initialvalue=s.get("name",""))
    if not name:
        return
    s["name"]=name
    try:
        s["age"]=int(simpledialog.askstring("Age","Alter:",initialvalue=str(s.get("age",0))) or 0)
    except:
        s["age"]=0
    safe_save(STUDENTS_PATH, students)
    refresh_list()

ctk.CTkButton(left, text="➕ Neuer Schüler", command=add_student).pack(pady=4, fill="x")
ctk.CTkButton(left, text="✏️ Bearbeiten", command=edit_student).pack(pady=4, fill="x")
ctk.CTkButton(left, text="🔄 Update prüfen", command=lambda: threading.Thread(target=check_for_updates_manual, daemon=True).start()).pack(pady=4, fill="x")

# center: editor
center = ctk.CTkFrame(app)
center.pack(side="left", fill="both", expand=True, padx=10, pady=10)
ctk.CTkLabel(center, text="Arbeitsblatt Text").pack(anchor="w")
txt = ctk.CTkTextbox(center, height=20)
txt.pack(fill="both", expand=True)
ctk.CTkButton(center, text="Als PDF speichern", command=lambda: save_pdf(txt.get("0.0","end").strip(), students[selected_idx]["name"] if selected_idx is not None else "Schueler")).pack(pady=6)

# right: info
right = ctk.CTkFrame(app, width=300)
right.pack(side="right", fill="y", padx=10, pady=10)
ctk.CTkLabel(right, text="Info & Hilfe").pack(pady=6)
ctk.CTkButton(right, text="Open download page", command=lambda: webbrowser.open("https://YOUR_VERCEL_DOMAIN")).pack(pady=6)

# run app
app.mainloop()
