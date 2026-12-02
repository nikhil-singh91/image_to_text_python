from pathlib import Path
from pypdf import PdfReader

base_dir = Path(__file__).resolve().parent
input_dir = base_dir / "samplefolder"
output_dir = base_dir / "extracted_images"

for pdf_path in sorted(input_dir.glob("*.pdf")):
    reader = PdfReader(pdf_path)
    pdf_out = output_dir / pdf_path.stem
    count = 0

    for page_num, page in enumerate(reader.pages, start=1):
        for img_num, img in enumerate(page.images, start=1):
            pdf_out.mkdir(parents=True, exist_ok=True)
            img_name = f"page_{page_num}_img_{img_num}_{Path(img.name).name}"
            (pdf_out / img_name).write_bytes(img.data)
            count += 1

    print(f"{pdf_path.name}: {count} images extracted")























    
