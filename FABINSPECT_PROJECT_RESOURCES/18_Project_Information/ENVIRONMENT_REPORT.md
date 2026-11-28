# Phase 1 environment

Checked on 2026-11-26. Windows NT reports build 10.0.26300. The imported inventory identifies Windows 11 Home and 15.63 GiB usable RAM. The user reports Intel Core i5-12500H, 16 GB RAM and Intel Iris Xe. The current shell reports 16 logical processors. CIM queries for OS edition, processor, RAM and display adapters returned 0x80041003 for root\cimv2. The D: drive reported 238,609,149,952 bytes free (222.2 GiB) via System.IO.DriveInfo.

| Tool | Observed |
|---|---|
| Python | 3.13.0, 64-bit, user-installed CPython. Python 3.11 was unavailable in the imported checks. The current `py -0p` returned no launcher registrations. |
| Pillow | 11.3.0 |
| Node.js | 26.13.1 |
| npm | 11.20.0 via npm.cmd |
| Git | 2.56.1.windows.1 |
| Docker | No CLI found on PATH |
| CUDA | No NVIDIA device reported by the user or earlier inventory. Neither nvidia-smi nor nvcc was found on PATH. |


CPU is the default for the Intel i5-12500H and Iris Xe system with 16 GB RAM. The isolated project environment uses Python 3.13.0, pip 24.2 from the bundled Python wheel and local Pillow 11.3.0. Pip check and five tests passed. Prior staging details remain in the [prior Phase 1 report](../results/evidence/prior-phase1-report.md).

PyTorch publishes Windows x64 CPU wheels for Python 3.13. Anomalib 2.7.1 metadata allows Python 3.13 and advertises a CPU extra. Resolve and pin compatible PyTorch, torchvision, Anomalib and transitive versions when that phase is authorised. Package metadata was checked and the ML stack was neither installed nor runtime tested. [PyTorch CPU wheel index](https://download.pytorch.org/whl/cpu/torch/) · [Anomalib release metadata](https://pypi.org/project/anomalib/2.7.1/)
