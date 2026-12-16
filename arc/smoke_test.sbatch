#!/bin/bash
# Proves the account, partition, environment and cached base model work. About 2 minutes.
#   sbatch --account=<your_slurm_account> ~/loesch-htr/arc/smoke_test.sbatch
#SBATCH --job-name=htr-smoke
#SBATCH --partition=l40s_normal_q
#SBATCH --nodes=1 --ntasks=1 --cpus-per-task=4
#SBATCH --gres=gpu:1
#SBATCH --time=0:15:00
#SBATCH --output=%x-%j.out
module reset
module load Miniforge3 2>/dev/null || module load Miniconda3
source activate $HOME/envs/htr 2>/dev/null || conda activate $HOME/envs/htr
export HF_HOME=$HOME/hf_cache HF_HUB_OFFLINE=1
nvidia-smi --query-gpu=name,memory.total --format=csv
python - <<'PY'
import torch
from PIL import Image, ImageDraw
from transformers import TrOCRProcessor, VisionEncoderDecoderModel
p = TrOCRProcessor.from_pretrained('dh-unibe/trocr-kurrent')
m = VisionEncoderDecoderModel.from_pretrained('dh-unibe/trocr-kurrent').cuda().eval()
img = Image.new('RGB', (600, 64), 'white'); ImageDraw.Draw(img).text((10, 20), 'Lieber Herr Professor', fill='black')
with torch.no_grad():
    out = m.generate(p(images=img, return_tensors='pt').pixel_values.cuda(), max_length=32)
print('model loads and runs on', torch.cuda.get_device_name(0), '-> output:', p.batch_decode(out, skip_special_tokens=True))
PY
