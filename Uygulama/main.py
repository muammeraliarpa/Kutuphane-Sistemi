import sys
import psycopg2
from datetime import date
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QLineEdit, QPushButton, 
                             QTableWidget, QTableWidgetItem, QMessageBox, 
                             QTabWidget, QComboBox, QFormLayout, QDateEdit, 
                             QHeaderView, QCheckBox, QGroupBox, QDialog, QStyle)
from PyQt6.QtCore import Qt, QDate
import pandas as pd
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from PyQt6.QtWidgets import QFileDialog 

# --- VERİTABANI AYARLARI ---
DB_CONFIG = {
    "host": "localhost",
    "database": "postgres",
    "user": "postgres",
    "password": "1234"
}

# --- VERİTABANI YÖNETİCİSİ ---
class DbManager:
    def __init__(self):
        self.conn = None
        self.connect()

    def connect(self):
        try:
            self.conn = psycopg2.connect(**DB_CONFIG)
            self.conn.autocommit = True
        except Exception as e:
            print(f"Veritabanı bağlantı hatası: {e}")

    def execute_query(self, query, params=None):
        try:
            with self.conn.cursor() as cur:
                cur.execute(query, params)
                return True, "İşlem Başarılı"
        except Exception as e:
            return False, str(e)

    def fetch_all(self, query, params=None):
        try:
            with self.conn.cursor() as cur:
                cur.execute(query, params)
                return cur.fetchall()
        except Exception as e:
            print(e)
            return []

    def call_procedure(self, proc_name, params):
        try:
            with self.conn.cursor() as cur:
                cur.execute(f"CALL {proc_name}({','.join(['%s']*len(params))})", params)
            return True, "İşlem Başarılı"
        except Exception as e:
            return False, str(e)

db = DbManager()
CURRENT_USER_ID = None 

# --- GİRİŞ EKRANI ---
class LoginWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Kütüphane Giriş")
        self.setFixedSize(300, 200)
        self.layout = QVBoxLayout()
        
        self.txt_user = QLineEdit()
        self.txt_user.setPlaceholderText("Kullanıcı Adı")
        self.txt_pass = QLineEdit()
        self.txt_pass.setPlaceholderText("Şifre")
        self.txt_pass.setEchoMode(QLineEdit.EchoMode.Password)
        
        self.btn_login = QPushButton("Giriş Yap")
        self.btn_login.clicked.connect(self.login)
        
        self.layout.addWidget(QLabel("Kütüphane Yönetim Sistemi"))
        self.layout.addWidget(self.txt_user)
        self.layout.addWidget(self.txt_pass)
        self.layout.addWidget(self.btn_login)
        self.setLayout(self.layout)

    def login(self):
        user = self.txt_user.text()
        pwd = self.txt_pass.text()
        
        res = db.fetch_all("SELECT KullaniciID, Rol FROM KULLANICI WHERE KullaniciAdi=%s AND Sifre=%s", (user, pwd))
        
        if res:
            global CURRENT_USER_ID
            CURRENT_USER_ID = res[0][0]
            self.main_window = MainWindow(user, res[0][1])
            self.main_window.show()
            self.close()
        else:
            QMessageBox.warning(self, "Hata", "Kullanıcı adı veya şifre hatalı!")

# --- ANA PENCERE ---
class MainWindow(QMainWindow):
    def __init__(self, username, role):
        super().__init__()
        self.setWindowTitle(f"Kütüphane Sistemi - {username} ({role})")
        self.setGeometry(100, 100, 1000, 700)
        
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        
        self.tabs.addTab(UyeYonetimi(), "Üye Yönetimi")
        self.tabs.addTab(KitapYonetimi(), "Kitap Yönetimi")
        self.tabs.addTab(OduncIslemleri(), "Ödünç Verme")
        self.tabs.addTab(TeslimIslemleri(), "Teslim Alma")
        self.tabs.addTab(CezaRapor(), "Cezalar")
        self.tabs.addTab(Raporlar(), "Raporlar")
        self.tabs.addTab(DinamikSorgu(), "Dinamik Sorgu")
        
        self.tabs.addTab(CikisTab(self), "Çıkış")

    def logout(self):
        self.close()
        
        global CURRENT_USER_ID
        CURRENT_USER_ID = None
        
        self.login_window = LoginWindow()
        self.login_window.show()
        
        
# --- YARDIMCI: TABLO GÜNCELLEME ---
def fill_table(table_widget, query, params=None, headers=None):
    data = db.fetch_all(query, params)
    table_widget.setRowCount(len(data))
    if data:
        table_widget.setColumnCount(len(data[0]))
        if headers: table_widget.setHorizontalHeaderLabels(headers)
        for r, row in enumerate(data):
            for c, val in enumerate(row):
                table_widget.setItem(r, c, QTableWidgetItem(str(val)))
        table_widget.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

# --- 1. ÜYE YÖNETİMİ ---
class UyeYonetimi(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        
        self.form_group = QGroupBox("Üye Bilgileri")
        form_layout = QHBoxLayout()
        
        self.inp_ad = QLineEdit(placeholderText="Ad")
        self.inp_soyad = QLineEdit(placeholderText="Soyad")
        self.inp_tel = QLineEdit(placeholderText="Telefon")
        self.inp_email = QLineEdit(placeholderText="Email")
        
        btn_layout = QVBoxLayout()
        btn_add = QPushButton("Ekle")
        btn_add.setStyleSheet("background-color: #ccffcc; color: black;") 
        btn_add.clicked.connect(self.add_uye)
        
        btn_update = QPushButton("Güncelle")
        btn_update.setStyleSheet("background-color: #fff4cc; color: black;") 
        btn_update.clicked.connect(self.update_uye)
        
        btn_layout.addWidget(btn_add)
        btn_layout.addWidget(btn_update)
        
        form_layout.addWidget(self.inp_ad)
        form_layout.addWidget(self.inp_soyad)
        form_layout.addWidget(self.inp_tel)
        form_layout.addWidget(self.inp_email)
        form_layout.addLayout(btn_layout)
        
        self.form_group.setLayout(form_layout)
        
        action_layout = QHBoxLayout()
        self.inp_search = QLineEdit(placeholderText="Üye Ara (Ad, Soyad veya Email)...")
        self.inp_search.textChanged.connect(self.load_data)
        
        btn_del = QPushButton("Seçili Üyeyi Sil")
        btn_del.setStyleSheet("background-color: #ffcccc; color: black;") 
        btn_del.clicked.connect(self.delete_uye)
        
        action_layout.addWidget(self.inp_search)
        action_layout.addWidget(btn_del)
        
        self.table = QTableWidget()
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.itemClicked.connect(self.satir_tiklandi)
        
        layout.addWidget(self.form_group)
        layout.addLayout(action_layout)
        layout.addWidget(self.table)
        self.setLayout(layout)
        self.load_data()

    def load_data(self):
        search = f"%{self.inp_search.text()}%"
        sql = """
            SELECT UyeID, Ad, Soyad, Email, Telefon, ToplamBorc 
            FROM UYE 
            WHERE Ad ILIKE %s OR Soyad ILIKE %s OR Email ILIKE %s 
            ORDER BY UyeID DESC
        """
        fill_table(self.table, sql, (search, search, search), ["ID", "Ad", "Soyad", "Email", "Tel", "Borç"])

    def satir_tiklandi(self):
        row = self.table.currentRow()
        if row >= 0:
            self.inp_ad.setText(self.table.item(row, 1).text())
            self.inp_soyad.setText(self.table.item(row, 2).text())
            self.inp_email.setText(self.table.item(row, 3).text())
            self.inp_tel.setText(self.table.item(row, 4).text())

    def add_uye(self):
        if not (self.inp_ad.text() and self.inp_soyad.text()):
            QMessageBox.warning(self, "Hata", "Ad ve Soyad zorunlu!")
            return
        status, msg = db.execute_query("INSERT INTO UYE (Ad, Soyad, Telefon, Email) VALUES (%s, %s, %s, %s)",
                                     (self.inp_ad.text(), self.inp_soyad.text(), self.inp_tel.text(), self.inp_email.text()))
        if status: 
            QMessageBox.information(self, "Başarılı", "Üye eklendi.")
            self.load_data()
            self.temizle()
        else: QMessageBox.critical(self, "Hata", msg)

    def update_uye(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Uyarı", "Lütfen güncellenecek üyeyi listeden seçin.")
            return
        
        uye_id = self.table.item(row, 0).text()
        
        if not (self.inp_ad.text() and self.inp_soyad.text()):
            QMessageBox.warning(self, "Hata", "Ad ve Soyad boş olamaz.")
            return

        sql = "UPDATE UYE SET Ad=%s, Soyad=%s, Telefon=%s, Email=%s WHERE UyeID=%s"
        status, msg = db.execute_query(sql, (
            self.inp_ad.text(), 
            self.inp_soyad.text(), 
            self.inp_tel.text(), 
            self.inp_email.text(), 
            uye_id
        ))
        
        if status: 
            QMessageBox.information(self, "Başarılı", "Üye bilgileri güncellendi.")
            self.load_data()
            self.temizle()
        else: 
            QMessageBox.critical(self, "Hata", msg)

    def delete_uye(self):
        row = self.table.currentRow()
        if row < 0: 
            QMessageBox.warning(self, "Uyarı", "Lütfen silinecek üyeyi listeden seçin.")
            return
            
        uye_id = self.table.item(row, 0).text()
        
        borc_metni = self.table.item(row, 5).text() 
        try:
            if float(borc_metni) > 0:
                QMessageBox.warning(self, "İşlem Engellendi", f"Bu üyenin {borc_metni} TL borcu bulunmaktadır.\nÖnce borç tahsil edilmelidir.")
                return
        except ValueError:
            pass

        res = db.fetch_all("SELECT COUNT(*) FROM ODUNC WHERE UyeID = %s AND TeslimTarihi IS NULL", (uye_id,))
        kitap_sayisi = res[0][0]
        
        if kitap_sayisi > 0:
            QMessageBox.warning(self, "İşlem Engellendi", f"Bu üyenin elinde teslim edilmemiş {kitap_sayisi} adet kitap var.\nÖnce kitaplar teslim alınmalıdır.")
            return

        dlg = QMessageBox.question(self, "Onay", "Üyeyi kalıcı olarak silmek istiyor musunuz?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        
        if dlg == QMessageBox.StandardButton.Yes:
            status, msg = db.execute_query("DELETE FROM UYE WHERE UyeID = %s", (uye_id,))
            if status: 
                QMessageBox.information(self, "Başarılı", "Üye kaydı silindi.")
                self.load_data()
                self.temizle()
            else: 
                QMessageBox.critical(self, "Hata", msg)

    def temizle(self):
        self.inp_ad.clear()
        self.inp_soyad.clear()
        self.inp_tel.clear()
        self.inp_email.clear()

# --- 2. KİTAP YÖNETİMİ ---
class KitapYonetimi(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        
        self.form = QGroupBox("Kitap Bilgileri")
        f_layout = QFormLayout()
        
        self.i_ad = QLineEdit()
        self.i_yazar = QLineEdit()
        self.i_kat = QComboBox()
        self.i_kat.addItems(["Roman", "Tarih", "Bilim", "Çocuk", "Eğitim"])
        self.i_yay = QLineEdit()
        self.i_yil = QLineEdit()
        self.i_adet = QLineEdit("1")
        
        btn_layout = QHBoxLayout()
        
        btn_ekle = QPushButton("Ekle")
        btn_ekle.setStyleSheet("background-color: #ccffcc; font-weight: bold; color: black;")
        btn_ekle.clicked.connect(self.ekle)
        
        btn_update = QPushButton("Güncelle")
        btn_update.setStyleSheet("background-color: #fff4cc; font-weight: bold; color: black;") # Sarı buton
        btn_update.clicked.connect(self.update_kitap)
        
        btn_layout.addWidget(btn_ekle)
        btn_layout.addWidget(btn_update)
        
        f_layout.addRow("Kitap Adı (*):", self.i_ad)
        f_layout.addRow("Yazar (*):", self.i_yazar)
        f_layout.addRow("Kategori (*):", self.i_kat)
        f_layout.addRow("Yayınevi (*):", self.i_yay)
        f_layout.addRow("Basım Yılı (*):", self.i_yil)
        f_layout.addRow("Toplam Adet (*):", self.i_adet)
        f_layout.addRow(btn_layout)
        self.form.setLayout(f_layout)
        
        action_layout = QHBoxLayout()
        
        self.search = QLineEdit(placeholderText="Kitap Ara...")
        self.search.textChanged.connect(self.load)
        
        self.btn_del = QPushButton("Seçili Kitabı Sil")
        self.btn_del.setStyleSheet("background-color: #ffcccc; color: black;")
        self.btn_del.clicked.connect(self.delete_kitap)
        
        self.btn_refresh = QPushButton("Yenile")
        try:
            icon = self.style().standardIcon(QStyle.StandardPixmap.SP_BrowserReload)
            self.btn_refresh.setIcon(icon)
        except:
            pass
        self.btn_refresh.clicked.connect(self.load)
        
        action_layout.addWidget(self.search)
        action_layout.addWidget(self.btn_del)
        action_layout.addWidget(self.btn_refresh)
        
        self.table = QTableWidget()
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.itemClicked.connect(self.satir_tiklandi)
        
        layout.addWidget(self.form)
        layout.addLayout(action_layout)
        layout.addWidget(self.table)
        self.setLayout(layout)
        self.load()

    def load(self):
        s = f"%{self.search.text()}%"
        sql = """
            SELECT KitapID, KitapAdi, Yazar, Kategori, Yayinevi, BasimYili, MevcutAdet, ToplamAdet 
            FROM KITAP 
            WHERE KitapAdi ILIKE %s 
            ORDER BY KitapID ASC
        """
        fill_table(self.table, sql, (s,), ["ID", "Ad", "Yazar", "Kategori", "Yayınevi", "Yıl", "Mevcut", "Toplam"])

    def satir_tiklandi(self):
        row = self.table.currentRow()
        if row >= 0:
            self.i_ad.setText(self.table.item(row, 1).text())
            self.i_yazar.setText(self.table.item(row, 2).text())
            self.i_kat.setCurrentText(self.table.item(row, 3).text())
            self.i_yay.setText(self.table.item(row, 4).text())
            self.i_yil.setText(self.table.item(row, 5).text())
            self.i_adet.setText(self.table.item(row, 7).text())

    def ekle(self):
        ad = self.i_ad.text().strip()
        yazar = self.i_yazar.text().strip()
        kat = self.i_kat.currentText()
        yay = self.i_yay.text().strip()
        yil_txt = self.i_yil.text().strip()
        adet_txt = self.i_adet.text().strip()

        if not (ad and yazar and kat and yay and yil_txt and adet_txt):
            QMessageBox.warning(self, "Eksik Bilgi", "Lütfen tüm alanları doldurunuz!")
            return

        try:
            yil = int(yil_txt)
            adet = int(adet_txt)
            if adet < 1:
                QMessageBox.warning(self, "Hata", "Adet en az 1 olmalıdır.")
                return

            status, msg = db.execute_query(
                "INSERT INTO KITAP (KitapAdi, Yazar, Kategori, Yayinevi, BasimYili, ToplamAdet, MevcutAdet) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (ad, yazar, kat, yay, yil, adet, adet)
            )
            
            if status: 
                QMessageBox.information(self, "Başarılı", "Kitap eklendi.")
                self.load()
                self.temizle()
            else: 
                QMessageBox.critical(self, "Hata", msg)
        except ValueError:
            QMessageBox.warning(self, "Hata", "Yıl ve Adet sayı olmalıdır.")

    # ---KİTAP GÜNCELLEME FONKSİYONU ---
    def update_kitap(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Uyarı", "Lütfen güncellenecek kitabı listeden seçin.")
            return
            
        kitap_id = self.table.item(row, 0).text()
        
        ad = self.i_ad.text().strip()
        yazar = self.i_yazar.text().strip()
        kat = self.i_kat.currentText()
        yay = self.i_yay.text().strip()
        yil_txt = self.i_yil.text().strip()
        yeni_toplam_txt = self.i_adet.text().strip()

        if not (ad and yazar and kat and yay and yil_txt and yeni_toplam_txt):
            QMessageBox.warning(self, "Eksik Bilgi", "Alanlar boş bırakılamaz.")
            return

        try:
            yeni_yil = int(yil_txt)
            yeni_toplam = int(yeni_toplam_txt)
            
            # 2. STOK HESAPLAMA
            res = db.fetch_all("SELECT ToplamAdet, MevcutAdet FROM KITAP WHERE KitapID = %s", (kitap_id,))
            if not res: return
            
            eski_toplam = res[0][0]
            eski_mevcut = res[0][1]
            
            disarida = eski_toplam - eski_mevcut
            
            yeni_mevcut = yeni_toplam - disarida
            
            if yeni_mevcut < 0:
                QMessageBox.critical(self, "Hata", 
                    f"Toplam adeti {yeni_toplam} yapamazsınız!\nÇünkü şu an üyelerde {disarida} adet kitap var.\nToplam sayı en az {disarida} olmalıdır.")
                return

            sql = """
                UPDATE KITAP 
                SET KitapAdi=%s, Yazar=%s, Kategori=%s, Yayinevi=%s, BasimYili=%s, ToplamAdet=%s, MevcutAdet=%s
                WHERE KitapID=%s
            """
            status, msg = db.execute_query(sql, (ad, yazar, kat, yay, yeni_yil, yeni_toplam, yeni_mevcut, kitap_id))
            
            if status:
                QMessageBox.information(self, "Başarılı", "Kitap bilgileri ve stok güncellendi.")
                self.load()
                self.temizle()
            else:
                QMessageBox.critical(self, "Hata", msg)

        except ValueError:
             QMessageBox.warning(self, "Hata", "Sayısal alanları kontrol ediniz.")

    def delete_kitap(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Uyarı", "Lütfen silinecek kitabı listeden seçin.")
            return
            
        kitap_id = self.table.item(row, 0).text()
        
        dlg = QMessageBox.question(self, "Onay", "Bu kitabı silmek istediğinize emin misiniz?", 
                                   QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        
        if dlg == QMessageBox.StandardButton.Yes:
            sql = "DELETE FROM KITAP WHERE KitapID = %s"
            status, msg = db.execute_query(sql, (kitap_id,))
            
            if status:
                QMessageBox.information(self, "Başarılı", "Kitap silindi.")
                self.load()
                self.temizle()
            else:
                QMessageBox.critical(self, "Hata", f"Silinemedi (Ödünç verilmiş olabilir):\n{msg}")

    def temizle(self):
        self.i_ad.clear()
        self.i_yazar.clear()
        self.i_yay.clear()
        self.i_yil.clear()
        self.i_adet.setText("1")

# --- 3. ÖDÜNÇ VERME EKRANI ---
class OduncIslemleri(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        
        self.cmb_uye = QComboBox()
        self.cmb_kitap = QComboBox()
        self.refresh_combos()
        
        btn_refresh = QPushButton("Listeleri Yenile")
        btn_refresh.clicked.connect(self.refresh_combos)
        
        btn_ver = QPushButton("Ödünç Ver (SP)")
        btn_ver.setStyleSheet("background-color: #ccffcc; font-weight: bold; padding: 10px")
        btn_ver.clicked.connect(self.odunc_ver)
        
        layout.addWidget(QLabel("Üye Seçin:"))
        layout.addWidget(self.cmb_uye)
        layout.addWidget(QLabel("Kitap Seçin:"))
        layout.addWidget(self.cmb_kitap)
        layout.addWidget(btn_refresh)
        layout.addWidget(btn_ver)
        layout.addStretch()
        self.setLayout(layout)

    def refresh_combos(self):
        self.cmb_uye.clear()
        self.cmb_kitap.clear()
        
        uyeler = db.fetch_all("SELECT UyeID, Ad, Soyad FROM UYE")
        for u in uyeler:
            self.cmb_uye.addItem(f"{u[0]} - {u[1]} {u[2]}", u[0])
            
        kitaplar = db.fetch_all("SELECT KitapID, KitapAdi, MevcutAdet FROM KITAP WHERE MevcutAdet > 0")
        for k in kitaplar:
            self.cmb_kitap.addItem(f"{k[0]} - {k[1]} (Stok: {k[2]})", k[0])

    def odunc_ver(self):
        uye_id = self.cmb_uye.currentData()
        kitap_id = self.cmb_kitap.currentData()
        
        if not uye_id or not kitap_id: return

        status, msg = db.call_procedure("sp_YeniOduncVer", (uye_id, kitap_id, CURRENT_USER_ID))
        
        if status:
            QMessageBox.information(self, "Başarılı", "Kitap başarıyla ödünç verildi.")
            self.refresh_combos()
        else:
            QMessageBox.critical(self, "Hata", f"İşlem Başarısız: {msg}")

# --- 4. TESLİM ALMA EKRANI ---
from datetime import datetime

class TeslimIslemleri(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        
        filter_group = QGroupBox("Arama / Filtreleme")
        filter_layout = QHBoxLayout()
        
        self.search_uye = QLineEdit()
        self.search_uye.setPlaceholderText("Üye Adı Ara...")
        self.search_uye.textChanged.connect(self.load)
        
        self.search_kitap = QLineEdit()
        self.search_kitap.setPlaceholderText("Kitap Adı Ara...")
        self.search_kitap.textChanged.connect(self.load)
        
        btn_yenile = QPushButton("Listeyi Yenile")
        btn_yenile.clicked.connect(self.load)
        
        filter_layout.addWidget(QLabel("Üye:"))
        filter_layout.addWidget(self.search_uye)
        filter_layout.addWidget(QLabel("Kitap:"))
        filter_layout.addWidget(self.search_kitap)
        filter_layout.addWidget(btn_yenile)
        
        filter_group.setLayout(filter_layout)
        
        self.table = QTableWidget()
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.itemClicked.connect(self.hesapla_anlik_ceza)
        
        action_layout = QVBoxLayout()
        
        date_box = QHBoxLayout()
        self.date_teslim = QDateEdit()
        self.date_teslim.setDate(QDate.currentDate())
        self.date_teslim.setCalendarPopup(True)
        self.date_teslim.setDisplayFormat("yyyy-MM-dd")
        self.date_teslim.dateChanged.connect(self.hesapla_anlik_ceza)
        
        date_box.addWidget(QLabel("Teslim Tarihi Seçiniz:"))
        date_box.addWidget(self.date_teslim)
        date_box.addStretch()
        
        self.lbl_ceza_bilgi = QLabel("Ceza Durumu: Kitap seçilmedi.")
        self.lbl_ceza_bilgi.setStyleSheet("font-size: 16px; font-weight: bold; color: gray; margin: 10px;")
        self.lbl_ceza_bilgi.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        btn_teslim = QPushButton("Seçili Kitabı Teslim Al")
        btn_teslim.setStyleSheet("background-color: #ccccff; padding: 15px; font-weight: bold; color: black; font-size: 14px;")
        btn_teslim.clicked.connect(self.teslim_al)
        
        action_layout.addLayout(date_box)
        action_layout.addWidget(self.lbl_ceza_bilgi)
        action_layout.addWidget(btn_teslim)
        
        layout.addWidget(filter_group)
        layout.addWidget(self.table)
        layout.addLayout(action_layout)
        
        self.setLayout(layout)
        self.load()

    def load(self):
        uye_ara = f"%{self.search_uye.text()}%"
        kitap_ara = f"%{self.search_kitap.text()}%"
        
        sql = """
        SELECT O.OduncID, U.Ad || ' ' || U.Soyad, K.KitapAdi, O.OduncTarihi, O.SonTeslimTarihi 
        FROM ODUNC O
        JOIN UYE U ON O.UyeID = U.UyeID
        JOIN KITAP K ON O.KitapID = K.KitapID
        WHERE O.TeslimTarihi IS NULL
        AND (U.Ad || ' ' || U.Soyad) ILIKE %s
        AND K.KitapAdi ILIKE %s
        ORDER BY O.OduncTarihi ASC
        """
        fill_table(self.table, sql, (uye_ara, kitap_ara), ["ID", "Üye", "Kitap", "Alış Tarihi", "Son Teslim"])
        self.lbl_ceza_bilgi.setText("Ceza Durumu: Kitap seçilmedi.")
        self.lbl_ceza_bilgi.setStyleSheet("font-size: 16px; font-weight: bold; color: gray; margin: 10px;")

    def hesapla_anlik_ceza(self):
        row = self.table.currentRow()
        if row < 0: return
        

        son_teslim_str = self.table.item(row, 4).text()
        
        secilen_tarih_q = self.date_teslim.date()
        
        try:
            son_teslim_date = datetime.strptime(son_teslim_str, "%Y-%m-%d").date()
            secilen_date = secilen_tarih_q.toPyDate()
            
            fark = (secilen_date - son_teslim_date).days
            
            if fark > 0:
                tutar = fark * 5.0 
                self.lbl_ceza_bilgi.setText(f"DİKKAT: {fark} gün gecikme var! Tahmini Ceza: {tutar} TL")
                self.lbl_ceza_bilgi.setStyleSheet("font-size: 18px; font-weight: bold; color: red; background-color: #ffeeee; border: 1px solid red; padding: 5px;")
            else:
                self.lbl_ceza_bilgi.setText("ZAMANINDA: Gecikme yok. Ceza: 0 TL")
                self.lbl_ceza_bilgi.setStyleSheet("font-size: 16px; font-weight: bold; color: green; margin: 10px;")
                
        except Exception as e:
            self.lbl_ceza_bilgi.setText("Tarih hesaplanamadı.")

    def teslim_al(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Uyarı", "Lütfen teslim alınacak kitabı listeden seçin.")
            return
            
        odunc_id = self.table.item(row, 0).text()
        tarih = self.date_teslim.date().toString("yyyy-MM-dd")
        
        if "DİKKAT" in self.lbl_ceza_bilgi.text():
            dlg = QMessageBox.question(self, "Ceza Onayı", f"{self.lbl_ceza_bilgi.text()}\n\nBu cezayı onaylayıp teslim alıyor musunuz?", 
                                       QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if dlg == QMessageBox.StandardButton.No:
                return

        status, msg = db.call_procedure("sp_KitapTeslimAl", (odunc_id, tarih))
        
        if status:
            QMessageBox.information(self, "Başarılı", "Kitap iade alındı.")
            self.load()
        else:
            QMessageBox.critical(self, "Hata", msg)

# --- 5. CEZA RAPOR VE FİLTRELEME EKRANI ---
class CezaRapor(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        
        grp_filter = QGroupBox("Filtreler")
        fl_layout = QFormLayout()
        
        date_layout = QHBoxLayout()
        self.date_bas = QDateEdit()
        self.date_bas.setDate(QDate.currentDate().addMonths(-1))
        self.date_bas.setCalendarPopup(True)
        self.date_bas.setDisplayFormat("yyyy-MM-dd")
        
        self.date_bit = QDateEdit()
        self.date_bit.setDate(QDate.currentDate())
        self.date_bit.setCalendarPopup(True)
        self.date_bit.setDisplayFormat("yyyy-MM-dd")
        
        date_layout.addWidget(QLabel("Başlangıç:"))
        date_layout.addWidget(self.date_bas)
        date_layout.addWidget(QLabel("Bitiş:"))
        date_layout.addWidget(self.date_bit)
        
        self.cmb_uye = QComboBox()
        self.cmb_uye.addItem("Tüm Üyeler", -1) 
        
        btn_sorgula = QPushButton("Cezaları Listele")
        btn_sorgula.setStyleSheet("background-color: #dddddd; font-weight: bold; color: black;")
        btn_sorgula.clicked.connect(self.load_data)
        
        fl_layout.addRow("Tarih Aralığı:", date_layout)
        fl_layout.addRow("Üye Seçimi:", self.cmb_uye)
        fl_layout.addRow(btn_sorgula)
        grp_filter.setLayout(fl_layout)
        
        self.lbl_info = QLabel("Seçili Üyenin Güncel Toplam Borcu: - TL")
        self.lbl_info.setStyleSheet("font-size: 14px; font-weight: bold; color: #cc0000; margin: 10px;")
        self.lbl_info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        self.table = QTableWidget()
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        
        layout.addWidget(grp_filter)
        layout.addWidget(self.lbl_info)
        layout.addWidget(self.table)
        self.setLayout(layout)
        
        self.load_members()
        self.load_data()

    def load_members(self):
        self.cmb_uye.clear()
        self.cmb_uye.addItem("Tüm Üyeler", -1)
        
        uyeler = db.fetch_all("SELECT UyeID, Ad, Soyad FROM UYE ORDER BY Ad ASC")
        for u in uyeler:
            self.cmb_uye.addItem(f"{u[1]} {u[2]} (ID: {u[0]})", u[0])

    def load_data(self):
        bas_tarih = self.date_bas.date().toString("yyyy-MM-dd")
        bit_tarih = self.date_bit.date().toString("yyyy-MM-dd")
        secili_uye_id = self.cmb_uye.currentData()
        
        base_sql = """
            SELECT 
                C.CezaID,
                U.Ad || ' ' || U.Soyad as UyeAd,
                K.KitapAdi,
                C.Tutar,
                C.OlusturmaTarihi,
                C.Aciklama
            FROM CEZA C
            JOIN UYE U ON C.UyeID = U.UyeID
            LEFT JOIN ODUNC O ON C.OduncID = O.OduncID
            LEFT JOIN KITAP K ON O.KitapID = K.KitapID
            WHERE C.OlusturmaTarihi BETWEEN %s AND %s
        """
        params = [bas_tarih, bit_tarih]
        
        if secili_uye_id != -1:
            base_sql += " AND C.UyeID = %s"
            params.append(secili_uye_id)
            
            res = db.fetch_all("SELECT ToplamBorc FROM UYE WHERE UyeID = %s", (secili_uye_id,))
            if res:
                borc = res[0][0]
                self.lbl_info.setText(f"Seçili Üyenin Güncel Toplam Borcu: {borc} TL")
        else:
            self.lbl_info.setText("Toplam Borç Bilgisi İçin Bir Üye Seçiniz.")
            
        base_sql += " ORDER BY C.CezaID DESC"
        
        fill_table(self.table, base_sql, tuple(params), ["ID", "Üye", "Kitap (Kaynak)", "Tutar", "Tarih", "Açıklama"])

# --- 6. RAPORLAR EKRANI ---
class Raporlar(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        
        self.cb_rapor = QComboBox()
        self.cb_rapor.addItems([
            "Geciken Kitaplar (Detaylı)", 
            "En Çok Ödünç Alınan Kitaplar", 
            "Üye Özet Raporu (ID ile)",
            "Detaylı Ödünç Geçmişi (Veren Görevli Dahil)",
            "En Aktif Üyeler (En Çok Kitap Alanlar)",  
            "En Çok Ceza Alan Üyeler (Tutar Bazlı)"  
        ])
        
        self.inp_param = QLineEdit()
        self.inp_param.setPlaceholderText("Üye ID (Sadece 'Üye Özet Raporu' İçin Gerekli)")
        
        btn_run = QPushButton("Raporu Çalıştır")
        btn_run.setStyleSheet("background-color: #e6e6fa; font-weight: bold; color: black;")
        btn_run.clicked.connect(self.run_report)
        
        self.table = QTableWidget()
        
        layout.addWidget(self.cb_rapor)
        layout.addWidget(self.inp_param)
        layout.addWidget(btn_run)
        layout.addWidget(self.table)
        self.setLayout(layout)

    def run_report(self):
        idx = self.cb_rapor.currentIndex()
        
        if idx == 0: 
            sql = """
            SELECT 
                U.Ad || ' ' || U.Soyad AS Uye, 
                K.KitapAdi, 
                O.SonTeslimTarihi, 
                (CURRENT_DATE - O.SonTeslimTarihi) AS GecikmeGunu -- SQL ile gün farkı hesabı
            FROM ODUNC O 
            JOIN UYE U ON O.UyeID = U.UyeID
            JOIN KITAP K ON O.KitapID = K.KitapID
            WHERE O.TeslimTarihi IS NULL AND O.SonTeslimTarihi < CURRENT_DATE
            ORDER BY GecikmeGunu DESC
            """
            fill_table(self.table, sql, None, ["Üye", "Kitap", "Son Teslim Tarihi", "Gecikme Süresi (Gün)"])
            
        elif idx == 1: 
            sql = """
            SELECT K.KitapAdi, COUNT(O.OduncID) as Sayi 
            FROM ODUNC O JOIN KITAP K ON O.KitapID = K.KitapID 
            GROUP BY K.KitapAdi ORDER BY Sayi DESC
            """
            fill_table(self.table, sql, None, ["Kitap Adı", "Toplam Ödünç Sayısı"])
            
        elif idx == 2: 
            if not self.inp_param.text().isdigit():
                QMessageBox.warning(self, "Hata", "Lütfen geçerli bir Üye ID girin")
                return
            sql = "SELECT * FROM sp_UyeOzetRapor(%s)"
            fill_table(self.table, sql, (self.inp_param.text(),), ["Ad Soyad", "Toplam Alınan", "Elindeki Kitap", "Toplam Ceza"])

        elif idx == 3: 
            sql = """
            SELECT 
                O.OduncID,
                U.Ad || ' ' || U.Soyad AS Uye,
                K.KitapAdi,
                Kul.KullaniciAdi AS VerenGorevli,
                O.OduncTarihi,
                O.SonTeslimTarihi
            FROM ODUNC O
            JOIN UYE U ON O.UyeID = U.UyeID
            JOIN KITAP K ON O.KitapID = K.KitapID
            JOIN KULLANICI Kul ON O.VerenKullaniciID = Kul.KullaniciID
            ORDER BY O.OduncTarihi DESC
            """
            fill_table(self.table, sql, None, ["ID", "Üye", "Kitap", "Veren Görevli", "Veriliş Tarihi", "Son Teslim"])

        elif idx == 4: 
            sql = """
            SELECT 
                U.UyeID,
                U.Ad,
                U.Soyad,
                COUNT(O.OduncID) as ToplamIslem
            FROM ODUNC O
            JOIN UYE U ON O.UyeID = U.UyeID
            GROUP BY U.UyeID, U.Ad, U.Soyad
            ORDER BY ToplamIslem DESC
            LIMIT 20 -- İlk 20 kişiyi getirir
            """
            fill_table(self.table, sql, None, ["Üye ID", "Ad", "Soyad", "Toplam Ödünç Alma Sayısı"])

        elif idx == 5:
            sql = """
            SELECT 
                U.UyeID,
                U.Ad,
                U.Soyad,
                SUM(C.Tutar) as ToplamCezaTutari
            FROM CEZA C
            JOIN UYE U ON C.UyeID = U.UyeID
            GROUP BY U.UyeID, U.Ad, U.Soyad
            ORDER BY ToplamCezaTutari DESC
            LIMIT 20
            """
            fill_table(self.table, sql, None, ["Üye ID", "Ad", "Soyad", "Toplam Ceza Tutarı (TL)"])

# --- 7. DİNAMİK SORGU EKRANI ---
class DinamikSorgu(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()
        
        grp = QGroupBox("Gelişmiş Filtreleme Seçenekleri")
        fl = QFormLayout()
        
        self.d_ad = QLineEdit()
        self.d_yazar = QLineEdit()
        self.d_kat = QComboBox()
        self.d_kat.addItems(["", "Roman", "Tarih", "Bilim", "Çocuk", "Eğitim"])
        
        year_layout = QHBoxLayout()
        self.d_min_yil = QLineEdit()
        self.d_min_yil.setPlaceholderText("Min (Örn: 2000)")
        self.d_max_yil = QLineEdit() 
        self.d_max_yil.setPlaceholderText("Max (Örn: 2023)")
        
        year_layout.addWidget(QLabel("Min:"))
        year_layout.addWidget(self.d_min_yil)
        year_layout.addWidget(QLabel("Max:"))
        year_layout.addWidget(self.d_max_yil)
        
        self.d_sadece_stok = QCheckBox("Sadece Stokta Olanlar (Mevcut > 0)")
        
        btn_layout = QHBoxLayout()
        
        btn_sorgula = QPushButton("Sorgula")
        btn_sorgula.setStyleSheet("background-color: #dddddd; font-weight: bold; color: black;")
        btn_sorgula.clicked.connect(self.sorgula)
        
        btn_excel = QPushButton("Excel İndir")
        btn_excel.setStyleSheet("background-color: #ccffcc; color: black;")
        btn_excel.clicked.connect(self.export_excel)
        
        btn_pdf = QPushButton("PDF İndir")
        btn_pdf.setStyleSheet("background-color: #ffcccc; color: black;")
        btn_pdf.clicked.connect(self.export_pdf)
        
        btn_layout.addWidget(btn_sorgula)
        btn_layout.addWidget(btn_excel)
        btn_layout.addWidget(btn_pdf)
        
        fl.addRow("Kitap Adı (İçerir):", self.d_ad)
        fl.addRow("Yazar (İçerir):", self.d_yazar)
        fl.addRow("Kategori:", self.d_kat)
        fl.addRow("Basım Yılı Aralığı:", year_layout)
        fl.addRow(self.d_sadece_stok)
        fl.addRow(btn_layout)
        
        grp.setLayout(fl)
        
        self.table = QTableWidget()
        
        layout.addWidget(grp)
        layout.addWidget(self.table)
        self.setLayout(layout)
        
    def sorgula(self):
        sql = "SELECT KitapID, KitapAdi, Yazar, Kategori, BasimYili, MevcutAdet FROM KITAP WHERE 1=1"
        params = []
        
        if self.d_ad.text():
            sql += " AND KitapAdi ILIKE %s"
            params.append(f"%{self.d_ad.text()}%")
            
        if self.d_yazar.text():
            sql += " AND Yazar ILIKE %s"
            params.append(f"%{self.d_yazar.text()}%")
            
        if self.d_kat.currentText():
            sql += " AND Kategori = %s"
            params.append(self.d_kat.currentText())
            
        if self.d_min_yil.text().isdigit():
            sql += " AND BasimYili >= %s"
            params.append(int(self.d_min_yil.text()))
            
        if self.d_max_yil.text().isdigit():
            sql += " AND BasimYili <= %s"
            params.append(int(self.d_max_yil.text()))
            
        if self.d_sadece_stok.isChecked():
            sql += " AND MevcutAdet > 0"
            
        sql += " ORDER BY KitapID ASC"
            
        fill_table(self.table, sql, tuple(params), ["ID", "Kitap", "Yazar", "Kategori", "Yıl", "Stok"])

    def export_excel(self):
        if self.table.rowCount() == 0:
            QMessageBox.warning(self, "Uyarı", "Dışa aktarılacak veri yok! Önce sorgulama yapın.")
            return

        try:
            path, _ = QFileDialog.getSaveFileName(self, "Excel Olarak Kaydet", "", "Excel Dosyası (*.xlsx)")
            if not path: return

            headers = [self.table.horizontalHeaderItem(i).text() for i in range(self.table.columnCount())]
            data = []  
            for row in range(self.table.rowCount()):
                row_data = []
                for col in range(self.table.columnCount()):
                    item = self.table.item(row, col)
                    row_data.append(item.text() if item else "")
                data.append(row_data)

            df = pd.DataFrame(data, columns=headers)
            df.to_excel(path, index=False)
            
            QMessageBox.information(self, "Başarılı", "Excel dosyası başarıyla oluşturuldu.")
            
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"Excel oluşturulurken hata: {str(e)}")

    def export_pdf(self):
        if self.table.rowCount() == 0:
            QMessageBox.warning(self, "Uyarı", "Dışa aktarılacak veri yok!")
            return

        try:
            path, _ = QFileDialog.getSaveFileName(self, "PDF Olarak Kaydet", "", "PDF Dosyası (*.pdf)")
            if not path: return

            doc = SimpleDocTemplate(path, pagesize=letter)
            elements = []
            
            styles = getSampleStyleSheet()
            elements.append(Paragraph("Kütüphane Sorgu Sonucu", styles['Title']))
            
            headers = [self.table.horizontalHeaderItem(i).text() for i in range(self.table.columnCount())]
            data = [headers] 
            
            for row in range(self.table.rowCount()):
                row_data = []
                for col in range(self.table.columnCount()):
                    item = self.table.item(row, col)
                    row_data.append(item.text() if item else "")
                data.append(row_data)

            t = Table(data)
            t.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey), 
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke), 
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige), 
                ('GRID', (0, 0), (-1, -1), 1, colors.black), 
            ]))
            
            elements.append(t)
            doc.build(elements)
            
            QMessageBox.information(self, "Başarılı", "PDF dosyası başarıyla oluşturuldu.")
            
        except Exception as e:
            QMessageBox.critical(self, "Hata", f"PDF oluşturulurken hata: {str(e)}")
        

# --- 8. ÇIKIŞ EKRANI ---
class CikisTab(QWidget):
    def __init__(self, main_window_instance):
        super().__init__()
        self.main_window = main_window_instance    
        
        layout = QVBoxLayout()
        
        lbl_info = QLabel("Oturumu kapatmak üzeresiniz.")
        lbl_info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_info.setStyleSheet("font-size: 16px; font-weight: bold; margin-bottom: 20px;")
        
        btn_logout = QPushButton("Güvenli Çıkış Yap")
        btn_logout.setFixedSize(200, 50)
        btn_logout.setStyleSheet("""
            QPushButton {
                background-color: #ff4444; 
                color: white; 
                font-weight: bold;   
                border-radius: 10px;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #ff0000;
            }
        """)
        btn_logout.clicked.connect(self.cikis_yap)
        
        layout.addStretch()
        layout.addWidget(lbl_info)
        layout.addWidget(btn_logout, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addStretch()
        self.setLayout(layout)

    def cikis_yap(self):
        dlg = QMessageBox.question(self, "Çıkış", "Oturumu kapatmak istediğinize emin misiniz?",
                                   QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        
        if dlg == QMessageBox.StandardButton.Yes:
            self.main_window.logout()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    login = LoginWindow()
    login.show()
    sys.exit(app.exec())
