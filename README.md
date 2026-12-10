# Tugas Besar Kecerdasan Buatan — Tahap 5

## Deskripsi

Proyek ini merupakan pengembangan lanjutan dari **Tugas Besar Kecerdasan Buatan
Tahap 2**, yang mengintegrasikan simulasi lingkungan **open field berbasis
grid**, pertempuran **turn-based** menggunakan _adversarial search_ (Minimax &
Alpha-Beta Pruning), serta penambahan sistem **Pre-Battle Drafting** otomatis
untuk konfigurasi tim NPC.

Sistem terdiri atas tiga mode utama secara berurutan:

1. **Overworld** — Pemain dan NPC bergerak pada lingkungan grid. NPC menggunakan
   algoritma **A\*** untuk pathfinding menuju posisi pemain.

2. **Select (Pre-Battle Drafting)** — Setelah pemain memilih 3 Pokémon, sistem
   memakai orchestrator multi-agent dan `PokemonSelectionEnv` untuk menyusun
   tim NPC dari pilihan yang tersisa. Team-drafter LLM memilih Pokémon satu per
   langkah; action mask mencegah duplikasi dan pilihan yang ada di tim pemain.

3. **Battle** — Pertempuran turn-based dengan transisi aksi melalui
   `PokemonBattleEnv`; NPC dapat memakai Minimax, Alpha-Beta Pruning, atau agen
   LLM.

## Fitur Utama Tahap 5

- **Multi-agent team drafting:** Orchestrator memberi tugas pada specialist
  team-drafter, memeriksa aksi legal melalui Gymnasium, lalu menyerahkan hasil
  dan refleksi draft ke battle specialist.

- **Pengali Keunggulan Elemen:** Membaca relasi dari `weaknesses.txt` (56
  pasangan antarelemen dari 17 elemen) yang diterapkan pada transisi _battle_
  (pengali damage 1.5x atau 1/1.5x).

## Struktur Program

```
tubes_pokemon/
├── README.md
├── requirements.txt
└── src/
    ├── main.py
    ├── battle.py
    ├── gym_envs.py
    ├── llm_harness.py
    ├── selection.py
    ├── maze.py
    ├── config.py
    ├── utils.py
    └── assets/
        └── weaknesses.txt
```

### Fungsi Utama Berkas

| Berkas         | Fungsi                                                                                                                                                                |
| -------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `main.py`      | Menjalankan _game loop_, navigasi overworld, transisi fase select, perulangan giliran _battle_, serta manajemen _debug overlay_.                                      |
| `battle.py`    | Mengatur state _battle_, logika aksi (`ATTACK`, `DEFEND`, `HEAL`, `REST`), transisi _simulate_move_ dengan pengali elemen, Minimax, Alpha-Beta, serta evaluasi state. |
| `gym_envs.py`  | Menyediakan environment Gymnasium untuk drafting tim rival dan transisi battle berbasis giliran, lengkap dengan action mask, reward, dan kondisi akhir episode.       |
| `selection.py` | Mengelola antarmuka pre-battle dan pilihan Pokémon pemain. Implementasi Hill Climbing/CSP lama tidak lagi digunakan untuk menyusun tim rival. |
| `maze.py`      | Membentuk representasi grid/graf dari peta dan hubungan antar-_node_.                                                                                                 |
| `config.py`    | Menyimpan konfigurasi sistem, parameter overworld, dan jenis AI _battle_.                                                                                             |
| `utils.py`     | Menyediakan fungsi untuk mengubah skala, rotasi, dan membalik sprite.                                                                                                 |
| `assets/`      | Menyimpan aset visual serta berkas relasi keunggulan elemen (`weaknesses.txt`).                                                                                       |

## Persyaratan & Instalasi

- **Python 3**
- **Pygame**
- **Gymnasium** (for the selection and battle environments)

Instalasi dependensi:

```bash
python -m pip install -r requirements.txt
```

Jalankan program dari folder `src` agar aset relatif seperti gambar dan font
dapat ditemukan:

```bash
cd src
python main.py
```

## Kontrol Permainan

| Tombol      | Fungsi                                                                                                                                                        |
| ----------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `↑ ↓ ← →`   | Menggerakkan pemain di overworld; menavigasi pilihan Pokémon dan aksi menu di Select/Battle.                                                                  |
| `1 / 2 / 3` | Memilih Pokémon untuk aksi atau target di _battle_.                                                                                                           |
| `SPACE`     | Di Select, pertama kali menjalankan multi-agent drafting (perlu API key) dan berikutnya masuk ke _battle_; melanjutkan giliran _battle_.                      |
| `M`         | Di luar Select, menampilkan/menyembunyikan log _battle_ dan mengganti tampilan peta asli di overworld.                                                        |
| `K`         | Mengganti AI _battle_ antara Minimax dan Alpha-Beta Pruning.                                                                                                  |
| `L`         | Mengaktifkan/menonaktifkan agen LLM untuk aksi rival di _battle_. Drafting tim rival selalu memakai multi-agent harness.                                      |
| `N`         | Menampilkan/menyembunyikan struktur _Node Tree_ di _battle_.                                                                                                  |
| `S / A / D` | Memilih bobot evaluasi _battle_: S (HP 10, DEF 2), A (HP 25, DEF 1), atau D (HP 2, DEF 15).                                                                   |
| `Q / W`     | Menggulir riwayat log _battle_.                                                                                                                               |
| `ESC`       | Keluar dari program.                                                                                                                                          |

## Multi-Agent + Gymnasium Harness

Harness memakai Gymnasium untuk membungkus dua fase yang dapat di-reset dan
dijalankan sebagai episode, mengikuti pola orchestrator, specialist, task ledger,
dan shared memory pada `11.pdf`; integrasi API mengikuti `10.pdf` dan referensi
`llm.pdf`:

- **Central orchestrator:** mempertahankan kendali fase dan memanggil specialist
  sebagai kemampuan terbatas. `team_drafter` menangani Select; setelah selesai,
  hasil draft dan refleksinya diserahkan ke `battle_strategist`. Keduanya berjalan
  berurutan karena battle bergantung pada roster hasil Select.
- **Koordinasi terukur:** task ledger mencatat assignment/status specialist dan
  message board menyimpan keputusan serta handoff. Shared memory handoff dibatasi
  pada hasil draft terkini; riwayat battle hanya menyimpan enam transisi.
- **PokemonSelectionEnv:** team-drafter menyusun tim rival satu Pokémon per
  langkah. Mask aksi melarang memilih Pokémon milik pemain atau memilih Pokémon
  yang sama dua kali; reward tiap langkah adalah skor matchup elemen.
- **PokemonBattleEnv:** aksi Gymnasium mencakup pilihan Pokémon, jurus, dan
  target. Lingkungan mengelola pergantian giliran, damage/PP, reward berbasis
  perubahan HP/pertahanan, kondisi menang/kalah, dan batas episode.
- **Perception & memory:** observasi terstruktur dan enam transisi terakhir
  diberikan kepada LLM untuk reasoning/refleksi.
- **Guardrails:** LLM hanya dapat memilih aksi dari daftar legal; respons
  divalidasi sebelum `env.step`. Jika drafting gagal, UI menampilkan error dan
  tetap di Select untuk retry—tidak beralih diam-diam ke CSP/Hill Climbing.
  Jika keputusan battle LLM gagal, aksi battle memakai Alpha-Beta.

Team drafting memerlukan API key. Tanpa key atau jika provider menolak request,
game akan tetap di Select dan meminta retry setelah masalah provider diperbaiki.
Minimax dan Alpha-Beta untuk battle tetap tersedia tanpa API. Atur variabel
berikut di terminal sebelum menjalankan game:

```bash
export POKEMON_LLM_API_KEY="your-api-key"
export POKEMON_LLM_MODEL="gpt-4o-mini"
# Opsional untuk provider yang kompatibel dengan OpenAI Chat Completions:
export POKEMON_LLM_BASE_URL="https://api.openai.com/v1"
cd src
python main.py
```

Di layar Select, tekan `SPACE` untuk meminta orchestrator menyusun tim rival
melalui Gymnasium. `L` hanya mengaktifkan/menonaktifkan specialist LLM untuk
aksi rival di Battle; langkah pemain dan rival sama-sama melewati
`PokemonBattleEnv`. Kedua
environment juga terdaftar untuk dipakai langsung:

```python
import gymnasium as gym
import gym_envs  # Registers both environment IDs.

selection_env = gym.make("PokemonSelection-v0")
observation, info = selection_env.reset(options={"player_team": [0, 1, 2]})

battle_env = gym.make("PokemonBattle-v0")
observation, info = battle_env.reset()
```

`PokemonBattle-v0` menerima `options={"player_team": ..., "rival_team": ...}`
saat `reset()`. Harness menggunakan API Chat Completions yang kompatibel dengan
OpenAI. Status permainan dan riwayat singkat dikirim ke provider saat agen
mengambil keputusan; jangan aktifkan jika data tersebut tidak boleh dikirim ke
layanan eksternal. API key dibaca dari environment, bukan disimpan di source
code.

## Pemodelan Team Drafting

- **State:** Tim pemain, tim rival yang sudah dipilih, slot yang sedang diisi,
  dan kandidat tersisa beserta skor matchup elemen.
- **Action:** Memilih satu kandidat legal untuk slot berikutnya.
- **Constraint:** Pokémon tim pemain dan pilihan rival sebelumnya tidak dapat
  dipilih ulang.
- **Reward:** Skor matchup elemen kandidat terhadap tim pemain; total draft
  diserahkan ke battle specialist sebagai shared context.

## Demo dan Repositori

- **Demo Web (GitHub Pages):** https://ariqahmadf-alt.github.io/tubes_pokemon/
- **Repositori Git:** https://github.com/ariqahmadf-alt/tubes_pokemon/tree/csp
- **Video Demo YouTube:** https://youtu.be/vEMODdwTfHw

## Tim Penyusun

- **Ariq Ahmad Fathir** — 2506752
- **Fakhri Fauzan** — 2501536
- **Osman Mammedov** — 2522057

**Program Studi Ilmu Komputer**  
**Fakultas Pendidikan Matematika dan Ilmu Pengetahuan Alam**  
**Universitas Pendidikan Indonesia**  
**2026**
