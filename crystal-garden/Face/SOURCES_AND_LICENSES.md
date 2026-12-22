# Sumber, atribusi dan status distribusi

## Implementasi NOVA

- D01 Contract 20261220_025746_261 menyediakan FACE_CONTRACT.py v1.0, kapabilitas dasar dan contoh tervalidasi. D02 Dispatcher 20261220_033447_955 menyediakan kontrak proses, isolasi dan regresi 41 uji.
- D03 Runtime 20261220_123813_430 menyediakan FACE_BACKEND.py, worker_adapters.py, owned_process.py, SIMULATED.py, bukti RT01–06 dan respons contoh yang jalurnya disamarkan. D04 mengubah pengikatan jalur, pemeriksaan ketersediaan, metadata kapabilitas dan dependensi pada inventaris historis. Algoritme inference worker tetap sama. SOURCE_INVENTORY.json mencatat asal dan hash.
- BENCHMARK_WORKER.py berasal dari P19B03_R2_20261220_021001_071 dan dipakai R3. CODEFORMER_WORKER.py berasal dari P19B04_CodeFormer_20261220_022123_976. FACE_SWAP_ADAPTER.py berasal dari P19C02_FaceSwap_20261220_023604_335. Studio bridge, painter_api dan editor_adapter berasal dari P19C03B_Work_20261220_024608_926442. Semua disertakan tanpa modifikasi.
- Metadata berasal dari manifest Face-Restoration, PROTECTED_BEFORE.json C03B, before.json D03, laporan audit C01, instalasi lokal, konfigurasi dan log D03. Foto sintetis dan hasil benchmark tidak dibundel. Hak distribusi publik kode NOVA tidak ditetapkan oleh paket ini.

## Kontributor eksternal

- Tencent ARC, Xintao Wang dan kontributor GFPGAN (github.com/TencentARC/GFPGAN). Shangchen Zhou dan kontributor CodeFormer (github.com/sczhou/CodeFormer). Xintao Wang dan kontributor facexlib (github.com/xinntao/facexlib). Tim chaiNNer dan kontributor Spandrel.
- InsightFace dan kontributor InSwapper, detektor serta pengenal buffalo_l. Microsoft dan komunitas ONNX Runtime. Jalur lokal ReActor merujuk ke Gourieff/ReActor.
- Tencent AI Lab, h94 dan kontributor IP-Adapter FaceID. Pengembang OpenAI CLIP, OpenCLIP, ControlNet dan ekstensi sd-webui-controlnet. AUTOMATIC1111 dan komunitas Stable Diffusion WebUI, serta kontributor Stable Diffusion SD1.5. Pembuat asli AniThing V3.0-Pruned belum dapat dikonfirmasi dari bukti lokal.
- Python Software Foundation dan komunitas Python, PyTorch, torchvision, Pillow, NumPy, OpenCV, ONNX, Transformers, Hugging Face, safetensors, xFormers, NVIDIA CUDA dan kontributor dependensi lain dalam RUNTIME_MANIFEST.json. Lisensi dan notices instalasi asli tetap berlaku. Tidak ada redistribusi lingkungan atau bobot.

## Lisensi OPEN

Izin penggunaan komersial dan redistribusi bobot, paket runtime serta integrasi keseluruhan belum disetujui. Empat bobot restorasi berstatus review required di sumber lokal. Lisensi kode, bobot, data pelatihan dan hak atas foto harus ditinjau secara terpisah. Jangan memublikasikan paket atau membundel dependensi sebelum izin setiap komponen terkonfirmasi.

## Provenance OPEN

MODEL_MANIFEST.json memuat SHA256 lokal, ukuran byte dan jalur terkonfigurasi. Tidak ada checksum yang diklaim telah diverifikasi penerbit. Sumber upstream yang disebut menunjukkan identifikasi dari inventaris lokal. Rantai distribusi salinan ReActor, ekstraksi buffalo_l, CLIP dan checkpoint AniThing memerlukan verifikasi lebih lanjut. Kecocokan byte dengan D03 tidak membuktikan asal penerbit maupun izin distribusi. Lisensi dan provenance yang terbuka adalah penghalang distribusi publik.
