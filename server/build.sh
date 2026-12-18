#!/usr/bin/env bash
# Hata olursa dur (Güvenlik kilidi)
set -o errexit

# 1. Kütüphaneleri yükle
# Projenin çalışması için gerekli tüm bağımlılıkları Python ortamına kurar
pip install -r requirements.txt

# Supabase's database certificate requires its published root in libpq's trust
# store. Keep HTTPS verification for the download and verify-full for Postgres.
python scripts/prepare_database_ca.py

# 2. Static dosyaları topla (CSS/JS)
# Statik dosyaları 'staticfiles' klasöründe birleştirir. 
# Bu işlem veritabanı bağlantısı gerektirmediği için build aşamasında güvenlidir.
python manage.py collectstatic --no-input

# Migration ve veri kurulumunu gözden geçirilmiş operatör adımında çalıştırın.
# Build/start komutlarına otomatik migration veya silme eklemeyin.
