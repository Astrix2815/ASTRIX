#!/usr/bin/env python3
"""Build verified WebP derivatives without changing or deleting source artwork."""
from __future__ import annotations
import argparse, json
from pathlib import Path
from PIL import Image, ImageOps, UnidentifiedImageError

IMAGE_EXTS={".png",".jpg",".jpeg",".webp"}
TEXT_EXTS={".py",".json",".toml",".yaml",".yml",".md",".txt",".html",".js",".ts",".css",".xml",".csv",".ini",".cfg"}
SKIP_DIRS={".git",".venv","venv","__pycache__","node_modules"}
MIN_BYTES=96*1024

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--root",type=Path,default=Path("."))
    ap.add_argument("--output",type=Path,required=True)
    ap.add_argument("--max-edge",type=int,default=2560)
    ap.add_argument("--quality",type=int,default=88)
    a=ap.parse_args()
    if not 256 <= a.max_edge <= 8192 or not 1 <= a.quality <= 100:
        ap.error("max-edge must be 256..8192 and quality 1..100")
    root=a.root.resolve(); out=a.output.resolve(); out.mkdir(parents=True,exist_ok=True)
    sources=[p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_EXTS
             and not any(x in SKIP_DIRS for x in p.relative_to(root).parts)
             and out not in p.parents]
    text_sources=[]
    for p in root.rglob("*"):
        if p.is_file() and p.suffix.lower() in TEXT_EXTS and not any(x in SKIP_DIRS for x in p.parts):
            try:
                if out in p.parents or p.stat().st_size>8*1024*1024: continue
                text_sources.append((p.relative_to(root).as_posix(),p.read_text(encoding="utf-8",errors="ignore")))
            except OSError: pass
    totals={"sources":len(sources),"converted":0,"skipped_small":0,"skipped_animated":0,
            "skipped_invalid":0,"skipped_larger":0,"source_bytes":0,"output_bytes":0,"literal_reference_hits":0}
    items=[]
    for src in sorted(sources):
        rel=src.relative_to(root).as_posix(); size=src.stat().st_size; totals["source_bytes"]+=size
        refs=[name for name,txt in text_sources if rel in txt]
        totals["literal_reference_hits"]+=len(refs)
        item={"source":rel,"source_bytes":size,"references":refs}
        if size<MIN_BYTES:
            item["status"]="skipped_small"; totals["skipped_small"]+=1; items.append(item); continue
        try:
            with Image.open(src) as original:
                if getattr(original,"is_animated",False) or getattr(original,"n_frames",1)>1:
                    item["status"]="skipped_animated"; totals["skipped_animated"]+=1; items.append(item); continue
                im=ImageOps.exif_transpose(original); old_dims=im.size
                im.thumbnail((a.max_edge,a.max_edge),Image.Resampling.LANCZOS)
                alpha=("A" in im.getbands()) or ("transparency" in im.info)
                im=im.convert("RGBA" if alpha else "RGB")
                relout=Path(rel+".webp"); dst=out/relout; dst.parent.mkdir(parents=True,exist_ok=True)
                im.save(dst,format="WEBP",quality=a.quality,method=6,exact=bool(alpha))
                with Image.open(dst) as check:
                    if check.format!="WEBP" or check.size!=im.size: raise ValueError("verification mismatch")
                    check.verify()
                outsize=dst.stat().st_size
                if outsize>=size:
                    dst.unlink(missing_ok=True); item.update({"status":"skipped_larger","candidate_bytes":outsize})
                    totals["skipped_larger"]+=1
                else:
                    item.update({"status":"converted","output":relout.as_posix(),"output_bytes":outsize,
                                 "original_dimensions":list(old_dims),"output_dimensions":list(im.size),
                                 "alpha":bool(alpha),"saving_percent":round((1-outsize/size)*100,2)})
                    totals["converted"]+=1; totals["output_bytes"]+=outsize
        except (OSError,ValueError,UnidentifiedImageError) as e:
            item.update({"status":"skipped_invalid","error":str(e)[:250]}); totals["skipped_invalid"]+=1
        items.append(item)
    manifest={"schema_version":1,"policy":{"originals_modified":False,"originals_deleted":False,
              "format":"WebP","max_edge":a.max_edge,"quality":a.quality,"min_source_bytes":MIN_BYTES},
              "totals":totals,"items":items,
              "warning":"Literal reference matches are not a complete inventory of dynamically constructed paths. No runtime references are changed."}
    (out/"manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(totals,ensure_ascii=False,indent=2))
    return 0 if totals["skipped_invalid"]==0 else 2
if __name__=="__main__": raise SystemExit(main())
