-- ==========================================
-- KÜTÜPHANE YÖNETİM SİSTEMİ
-- ==========================================

-- 1. TEMİZLİK
DROP TABLE IF EXISTS LOG_ISLEM CASCADE;
DROP TABLE IF EXISTS CEZA CASCADE;
DROP TABLE IF EXISTS ODUNC CASCADE;
DROP TABLE IF EXISTS KITAP CASCADE;
DROP TABLE IF EXISTS UYE CASCADE;
DROP TABLE IF EXISTS KULLANICI CASCADE;

-- 2. TABLO TASARIMLARI

CREATE TABLE KULLANICI (
    KullaniciID SERIAL PRIMARY KEY,
    KullaniciAdi VARCHAR(50) NOT NULL UNIQUE,
    Sifre VARCHAR(50) NOT NULL,
    Rol VARCHAR(20) NOT NULL
);

CREATE TABLE UYE (
    UyeID SERIAL PRIMARY KEY,
    Ad VARCHAR(50) NOT NULL,
    Soyad VARCHAR(50) NOT NULL,
    Email VARCHAR(100),
    Telefon VARCHAR(20),
    ToplamBorc DECIMAL(10,2) DEFAULT 0,
    KayitTarihi DATE DEFAULT CURRENT_DATE
);

CREATE TABLE KITAP (
    KitapID SERIAL PRIMARY KEY,
    KitapAdi VARCHAR(100) NOT NULL,
    Yazar VARCHAR(100),
    Kategori VARCHAR(50),
    Yayinevi VARCHAR(100),
    BasimYili INT,
    ToplamAdet INT DEFAULT 1,
    MevcutAdet INT DEFAULT 1
);

CREATE TABLE ODUNC (
    OduncID SERIAL PRIMARY KEY,
    UyeID INT REFERENCES UYE(UyeID),
    KitapID INT REFERENCES KITAP(KitapID),
    VerenKullaniciID INT REFERENCES KULLANICI(KullaniciID),
    OduncTarihi DATE DEFAULT CURRENT_DATE,
    SonTeslimTarihi DATE,
    TeslimTarihi DATE
);

CREATE TABLE CEZA (
    CezaID SERIAL PRIMARY KEY,
    UyeID INT REFERENCES UYE(UyeID),
    OduncID INT REFERENCES ODUNC(OduncID),
    Tutar DECIMAL(10,2) NOT NULL,
    OlusturmaTarihi DATE DEFAULT CURRENT_DATE,
    Aciklama VARCHAR(200)
);

CREATE TABLE LOG_ISLEM (
    LogID SERIAL PRIMARY KEY,
    TabloAdi VARCHAR(50),
    IslemTuru VARCHAR(20),
    Tarih TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    Aciklama TEXT
);

-- 3. TRIGGERLAR (OTOMASYONLAR)

-- 3.1 Ödünç Verilince Stok Düşür
CREATE OR REPLACE FUNCTION fn_tr_odunc_insert() RETURNS TRIGGER AS $$
BEGIN
    UPDATE KITAP SET MevcutAdet = MevcutAdet - 1 WHERE KitapID = NEW.KitapID;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER TR_ODUNC_INSERT AFTER INSERT ON ODUNC
FOR EACH ROW EXECUTE FUNCTION fn_tr_odunc_insert();

-- 3.2 Teslim Alınınca Stok Artır
CREATE OR REPLACE FUNCTION fn_tr_odunc_update_teslim() RETURNS TRIGGER AS $$
BEGIN
    IF OLD.TeslimTarihi IS NULL AND NEW.TeslimTarihi IS NOT NULL THEN
        UPDATE KITAP SET MevcutAdet = MevcutAdet + 1 WHERE KitapID = NEW.KitapID;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER TR_ODUNC_UPDATE_TESLIM AFTER UPDATE ON ODUNC
FOR EACH ROW EXECUTE FUNCTION fn_tr_odunc_update_teslim();

-- 3.3 Ceza Eklenince Üye Borcunu Artır
CREATE OR REPLACE FUNCTION fn_tr_ceza_insert() RETURNS TRIGGER AS $$
BEGIN
    UPDATE UYE SET ToplamBorc = ToplamBorc + NEW.Tutar WHERE UyeID = NEW.UyeID;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER TR_CEZA_INSERT AFTER INSERT ON CEZA
FOR EACH ROW EXECUTE FUNCTION fn_tr_ceza_insert();

-- 3.4 Silme Koruması
CREATE OR REPLACE FUNCTION fn_tr_uye_delete_check() RETURNS TRIGGER AS $$
DECLARE
    aktif_odunc_sayisi INT;
BEGIN
    SELECT COUNT(*) INTO aktif_odunc_sayisi FROM ODUNC WHERE UyeID = OLD.UyeID AND TeslimTarihi IS NULL;
    IF OLD.ToplamBorc > 0 THEN RAISE EXCEPTION 'Üyenin borcu var, silinemez!'; END IF;
    IF aktif_odunc_sayisi > 0 THEN RAISE EXCEPTION 'Üyenin teslim etmediği kitaplar var, silinemez!'; END IF;
    RETURN OLD;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER TR_UYE_DELETE_BLOCK BEFORE DELETE ON UYE
FOR EACH ROW EXECUTE FUNCTION fn_tr_uye_delete_check();

-- 4. PROSEDÜRLER

-- 4.1 Ödünç Verme
CREATE OR REPLACE PROCEDURE sp_YeniOduncVer(p_UyeID INT, p_KitapID INT, p_KullaniciID INT)
LANGUAGE plpgsql AS $$
DECLARE
    v_Stok INT;
BEGIN
    SELECT MevcutAdet INTO v_Stok FROM KITAP WHERE KitapID = p_KitapID;
    IF v_Stok <= 0 THEN RAISE EXCEPTION 'Stok yok!'; END IF;

    INSERT INTO ODUNC (UyeID, KitapID, VerenKullaniciID, SonTeslimTarihi)
    VALUES (p_UyeID, p_KitapID, p_KullaniciID, CURRENT_DATE + INTERVAL '15 days');
END;
$$;

-- 4.2 Kitap Teslim Alma
CREATE OR REPLACE PROCEDURE sp_KitapTeslimAl(p_OduncID INT, p_TeslimTarihi DATE)
LANGUAGE plpgsql AS $$
DECLARE
    v_SonTeslim DATE;
    v_UyeID INT;
    v_Gecikme INT;
    v_CezaTutar DECIMAL(10,2);
BEGIN
    SELECT SonTeslimTarihi, UyeID INTO v_SonTeslim, v_UyeID FROM ODUNC WHERE OduncID = p_OduncID;
    
    UPDATE ODUNC SET TeslimTarihi = p_TeslimTarihi WHERE OduncID = p_OduncID;
    
    IF p_TeslimTarihi > v_SonTeslim THEN
        v_Gecikme := (p_TeslimTarihi - v_SonTeslim)::INTEGER;
        v_CezaTutar := v_Gecikme * 5.0;
        
        INSERT INTO CEZA (UyeID, OduncID, Tutar, Aciklama)
        VALUES (v_UyeID, p_OduncID, v_CezaTutar, v_Gecikme || ' gün gecikme cezası.');
    END IF;
END;
$$;

-- 4.3 Rapor Fonksiyonu
CREATE OR REPLACE FUNCTION sp_UyeOzetRapor(p_UyeID INT)
RETURNS TABLE (AdSoyad TEXT, ToplamAlinanKitap BIGINT, AktifKitapSayisi BIGINT, ToplamCeza DECIMAL) 
LANGUAGE plpgsql AS $$
BEGIN
    RETURN QUERY SELECT (U.Ad || ' ' || U.Soyad)::TEXT,
    (SELECT COUNT(*) FROM ODUNC WHERE UyeID = p_UyeID),
    (SELECT COUNT(*) FROM ODUNC WHERE UyeID = p_UyeID AND TeslimTarihi IS NULL),
    COALESCE(U.ToplamBorc, 0) FROM UYE U WHERE U.UyeID = p_UyeID;
END;
$$;

-- 5. VERİ GİRİŞİ

-- Kullanıcılar
INSERT INTO KULLANICI (KullaniciAdi, Sifre, Rol) VALUES ('admin', '1234', 'Admin');
INSERT INTO KULLANICI (KullaniciAdi, Sifre, Rol) VALUES ('memur', '1234', 'Gorevli');

-- Kitaplar
INSERT INTO KITAP (KitapAdi, Yazar, Kategori, Yayinevi, BasimYili, ToplamAdet, MevcutAdet) 
VALUES ('Nutuk', 'M.Kemal Atatürk', 'Tarih', 'İş Bankası', 1927, 10, 10);
INSERT INTO KITAP (KitapAdi, Yazar, Kategori, Yayinevi, BasimYili, ToplamAdet, MevcutAdet) 
VALUES ('Sefiller', 'Victor Hugo', 'Roman', 'Can', 1862, 5, 5);

-- Üyeler
INSERT INTO UYE (Ad, Soyad, Email, Telefon) VALUES ('Ahmet', 'Yilmaz', 'ahmet@mail.com', '5551112233');
INSERT INTO UYE (Ad, Soyad, Email, Telefon) VALUES ('Mehmet', 'Demir', 'mehmet@mail.com', '5554445566');

-- Örnek Ödünç: Ahmet 'Nutuk' kitabını BUGÜN alıyor.
-- Son Teslim: Bugün + 15 Gün.
INSERT INTO ODUNC (UyeID, KitapID, VerenKullaniciID, OduncTarihi, SonTeslimTarihi)
VALUES (1, 1, 1, CURRENT_DATE, CURRENT_DATE + INTERVAL '15 days');


-- ==========================================
-- SENARYO: AYŞE KİTABI ALDI AMA HALA GETİRMEDİ
-- ==========================================

-- 1. Yeni Üye Ekle (Ayşe Geciken)
INSERT INTO UYE (Ad, Soyad, Email, Telefon) 
VALUES ('Ayşe', 'Geciken', 'ayse.geciken@mail.com', '5559876543');

-- 2. Geçmişe Dönük Ödünç Kaydı (TESLİM TARİHİ NULL)
-- Senaryo: Kitabı 25 gün önce aldı.
-- Son Teslim Tarihi: 10 gün önceydi.
-- TeslimTarihi: NULL (Kitap hala Ayşe'de, geri getirmedi)
INSERT INTO ODUNC (UyeID, KitapID, VerenKullaniciID, OduncTarihi, SonTeslimTarihi, TeslimTarihi)
VALUES (
    (SELECT UyeID FROM UYE WHERE Email = 'ayse.geciken@mail.com'),
    (SELECT KitapID FROM KITAP WHERE KitapAdi = 'Sefiller'),
    1, -- Admin vermiş
    CURRENT_DATE - INTERVAL '25 days',
    CURRENT_DATE - INTERVAL '10 days',
    NULL 
);
