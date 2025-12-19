from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List
import psycopg2
from psycopg2.extras import RealDictCursor
import os
from datetime import datetime
from contextlib import contextmanager

app = FastAPI(title="Product Service", version="1.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Database configuration
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': os.getenv('DB_PORT', '5432'),
    'database': os.getenv('DB_NAME', 'products'),
    'user': os.getenv('DB_USER', 'productuser'),
    'password': os.getenv('DB_PASSWORD', 'productpass')
}

def row_to_dict(row):
    if row is None:
        return None
    return dict(row)

class Mahasiswa(BaseModel):
    nim: str
    nama: str
    jurusan: str
    angkatan: int = Field(ge=0)

# Database connection pool
@contextmanager
def get_db_connection():
    conn = psycopg2.connect(**DB_CONFIG)
    try:
        yield conn
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

@app.on_event("startup")
async def startup_event():
    try:
        with get_db_connection() as conn:
            print("Acad Service: Connected to PostgreSQL")
    except Exception as e:
        print(f"Acad Service: PostgreSQL connection error: {e}")

# Health check
@app.get("/health")
async def health_check():
    return {
        "status": "Acad Service is running",
        "timestamp": datetime.now().isoformat()
    }

@app.get("/api/acad/mahasiswa")
async def get_mahasiswas():
    try:
        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            query = "SELECT * FROM mahasiswa"

            cursor.execute(query)
            rows = cursor.fetchall()

            return [{"nim": row[0], "nama": row[1], "jurusan": row[2], "angkatan": row[3]} for row in rows]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
@app.get("/api/acad/ips")
async def get_ips_mahasiswa(nim: Optional[str] = Query("22002", description="NIM Mahasiswa")):
    try:
        # Definisi Bobot Nilai sesuai db_kelas.sql
        bobot_nilai = {
            'A': 4.0, 'A-': 3.75, 'B+': 3.5, 'B': 3.0, 
            'B-': 2.75, 'C+': 2.5, 'C': 2.0, 'D': 1.0, 'E': 0.0
        }

        with get_db_connection() as conn:
            cursor = conn.cursor()
            
            # Query diganti parameternya agar dinamis (menggunakan %s untuk keamanan)
            query = """
                SELECT m.nim, m.nama, m.jurusan, krs.nilai, mk.sks 
                FROM mahasiswa m 
                JOIN krs ON krs.nim = m.nim 
                JOIN mata_kuliah mk ON mk.kode_mk = krs.kode_mk 
                WHERE m.nim = %s
            """
            
            # Jalankan query dengan parameter nim
            cursor.execute(query, (nim,))
            rows = cursor.fetchall()
            
            if not rows:
                return {"message": f"Data nilai untuk NIM {nim} tidak ditemukan"}

            total_bobot_kali_sks = 0
            total_sks = 0
            nama_mhs = rows[0][1] # Ambil nama dari baris pertama

            # Loop hasil query
            for row in rows:
                # row[3] adalah nilai huruf (char), row[4] adalah sks (int)
                nilai_huruf = row[3].strip() # strip() untuk buang spasi jika ada
                sks = row[4]
                
                # Ambil bobot dari dictionary, default 0 jika tidak ada
                nilai_angka = bobot_nilai.get(nilai_huruf, 0.0)
                
                # Rumus: (Nilai Angka * SKS)
                total_bobot_kali_sks += (nilai_angka * sks)
                total_sks += sks

            # Hitung IPS Akhir
            ips = 0.0
            if total_sks > 0:
                ips = total_bobot_kali_sks / total_sks

            return {
                "nim": nim,
                "nama": nama_mhs,
                "total_sks": total_sks,
                "ips": round(ips, 2) # Bulatkan 2 angka desimal
            }

    except Exception as e:
        print(f"Error: {e}") # Log error ke terminal
        raise HTTPException(status_code=500, detail=str(e))