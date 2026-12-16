#!/usr/bin/env python3
"""Fine-tune a TrOCR line model on Lösch's hand (step 6b). Runs on one GPU (ARC Falcon L40S).

Usage: python train_trocr.py --data <dir with lines.tsv and img/> --out <model dir>
       [--base dh-unibe/trocr-kurrent] [--epochs 20] [--batch 16] [--lr 3e-5]

Train on split=pilot, validate and score on split=test (the fixed held-out letters).
Writes the best model (lowest test CER) to --out, plus test_predictions.tsv and scores.json.
"""
import argparse, csv, json, os
import torch
from PIL import Image
from torch.utils.data import Dataset
from transformers import (TrOCRProcessor, VisionEncoderDecoderModel, Seq2SeqTrainer,
                          Seq2SeqTrainingArguments, default_data_collator)
import jiwer


class Lines(Dataset):
    def __init__(self, root, rows, processor, max_len=128):
        self.root, self.rows, self.p, self.max_len = root, rows, processor, max_len

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        r = self.rows[i]
        img = Image.open(os.path.join(self.root, r['file'])).convert('RGB')
        pix = self.p(images=img, return_tensors='pt').pixel_values[0]
        ids = self.p.tokenizer(r['text'], padding='max_length', truncation=True, max_length=self.max_len).input_ids
        ids = [t if t != self.p.tokenizer.pad_token_id else -100 for t in ids]
        return {'pixel_values': pix, 'labels': torch.tensor(ids)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--base', default='dh-unibe/trocr-kurrent')
    ap.add_argument('--epochs', type=int, default=20); ap.add_argument('--batch', type=int, default=16)
    ap.add_argument('--lr', type=float, default=3e-5)
    a = ap.parse_args()

    rows = list(csv.DictReader(open(os.path.join(a.data, 'lines.tsv'), encoding='utf-8'), delimiter='\t'))
    train = [r for r in rows if r['split'] == 'pilot']; test = [r for r in rows if r['split'] == 'test']
    print(f'{len(train)} training lines, {len(test)} test lines')

    proc = TrOCRProcessor.from_pretrained(a.base)
    model = VisionEncoderDecoderModel.from_pretrained(a.base)
    model.config.decoder_start_token_id = model.config.decoder_start_token_id or proc.tokenizer.cls_token_id
    model.config.pad_token_id = proc.tokenizer.pad_token_id
    model.generation_config.max_length = 128
    model.generation_config.num_beams = 4

    def metrics(pred):
        hyp = proc.batch_decode(pred.predictions, skip_special_tokens=True)
        lab = pred.label_ids.copy(); lab[lab == -100] = proc.tokenizer.pad_token_id
        ref = proc.batch_decode(lab, skip_special_tokens=True)
        return {'cer': jiwer.cer(ref, hyp), 'wer': jiwer.wer(ref, hyp)}

    args = Seq2SeqTrainingArguments(
        output_dir=a.out, per_device_train_batch_size=a.batch, per_device_eval_batch_size=a.batch,
        num_train_epochs=a.epochs, learning_rate=a.lr, warmup_ratio=0.05, weight_decay=0.01,
        bf16=torch.cuda.is_available(), predict_with_generate=True,
        eval_strategy='epoch', save_strategy='epoch', save_total_limit=2,
        load_best_model_at_end=True, metric_for_best_model='cer', greater_is_better=False,
        logging_steps=20, report_to=[], dataloader_num_workers=4)
    trainer = Seq2SeqTrainer(model=model, args=args, train_dataset=Lines(a.data, train, proc),
                             eval_dataset=Lines(a.data, test, proc), data_collator=default_data_collator,
                             compute_metrics=metrics)
    trainer.train()
    trainer.save_model(a.out); proc.save_pretrained(a.out)

    # final scoring on the test lines, with the text written out for review
    model = trainer.model.eval()
    dev = model.device; hyps = []
    for i in range(0, len(test), a.batch):
        batch = test[i:i + a.batch]
        pix = proc(images=[Image.open(os.path.join(a.data, r['file'])).convert('RGB') for r in batch],
                   return_tensors='pt').pixel_values.to(dev)
        with torch.no_grad():
            out = model.generate(pix)
        hyps += proc.batch_decode(out, skip_special_tokens=True)
    refs = [r['text'] for r in test]
    scores = {'base': a.base, 'train_lines': len(train), 'test_lines': len(test),
              'cer': jiwer.cer(refs, hyps), 'wer': jiwer.wer(refs, hyps)}
    json.dump(scores, open(os.path.join(a.out, 'scores.json'), 'w'), indent=2)
    with open(os.path.join(a.out, 'test_predictions.tsv'), 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter='\t'); w.writerow(['file', 'reference', 'prediction'])
        for r, h in zip(test, hyps): w.writerow([r['file'], r['text'], h])
    print(json.dumps(scores, indent=2))


if __name__ == '__main__':
    main()
