#!/bin/bash
# Fine-tune TrOCR-Kurrent on the pilot lines (step 6b).
#   1. upload lines.zip (from make_lines.py) to /scratch/$USER/htr/ and unzip it there
#   2. sbatch --account=<your_slurm_account> ~/loesch-htr/arc/train.sbatch
#SBATCH --job-name=htr-train
#SBATCH --partition=l40s_normal_q
#SBATCH --nodes=1 --ntasks=1 --cpus-per-task=8
#SBATCH --gres=gpu:1
#SBATCH --gres-flags=enforce-binding
#SBATCH --time=4:00:00
#SBATCH --output=%x-%j.out
module reset
module load Miniforge3 2>/dev/null || module load Miniconda3
source activate $HOME/envs/htr 2>/dev/null || conda activate $HOME/envs/htr
export HF_HOME=$HOME/hf_cache HF_HUB_OFFLINE=1
DATA=/scratch/$USER/htr/lines
OUT=/scratch/$USER/htr/model_$(date +%Y%m%d_%H%M)
python ~/loesch-htr/scripts/train_trocr.py --data "$DATA" --out "$OUT" --epochs 20 --batch 16
echo "model and scores in $OUT"
