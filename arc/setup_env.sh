#!/bin/bash
# One-time setup of the Python environment on ARC Falcon (run inside an interactive GPU job,
# because ARC asks for environments to be built on the node type they run on):
#   salloc --account=<your_slurm_account> --partition=l40s_normal_q --gres=gpu:1 --cpus-per-task=4 --time=1:00:00
#   srun --pty bash
#   bash ~/loesch-htr/arc/setup_env.sh
set -euo pipefail
module reset
# Conda module name differs between ARC releases; this picks whichever is installed.
module load Miniforge3 2>/dev/null || module load Miniconda3
ENV=$HOME/envs/htr
conda create -y -p "$ENV" python=3.11
source activate "$ENV" 2>/dev/null || conda activate "$ENV"
pip install --upgrade pip
pip install torch torchvision                     # PyPI wheels bundle CUDA 12 runtime
pip install "transformers>=4.44" accelerate datasets jiwer pillow sentencepiece
python - <<'PY'
import torch, transformers
print('torch', torch.__version__, '| CUDA available:', torch.cuda.is_available(),
      '|', torch.cuda.get_device_name(0) if torch.cuda.is_available() else '-')
print('transformers', transformers.__version__)
PY
# Download the base model once (compute nodes may not reach the internet)
export HF_HOME=$HOME/hf_cache
python -c "from transformers import TrOCRProcessor, VisionEncoderDecoderModel as M; TrOCRProcessor.from_pretrained('dh-unibe/trocr-kurrent'); M.from_pretrained('dh-unibe/trocr-kurrent'); print('base model cached in', '$HF_HOME')"
