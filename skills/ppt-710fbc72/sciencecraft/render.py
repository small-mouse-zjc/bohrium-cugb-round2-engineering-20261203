"""Export previews from the actual editable artifact, never from a reconstruction."""
from __future__ import annotations
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import fitz
from PIL import Image
from .common import write_json, finite


def pdf_pages(source, directory, dpi=144):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    outputs = []
    with fitz.open(source) as document:
        for i, page in enumerate(document):
            target = directory / f"page-{i+1:03d}.png"
            page.get_pixmap(dpi=int(dpi), alpha=False).save(target)
            outputs.append(str(target))
    return outputs


def svg_exports(source, dpi=200, width_mm=None, height_mm=None):
    source = Path(source)
    pdf = source.with_suffix('.pdf')
    png = source.with_suffix('.png')
    # MuPDF consumes the real SVG; text and paths remain vector objects in PDF.
    with fitz.open(source) as svg:
        data = svg.convert_to_pdf()
    with fitz.open(stream=data, filetype='pdf') as document:
        if width_mm is not None or height_mm is not None:
            page=document[0]
            aspect=page.rect.width/page.rect.height
            w=finite(width_mm,'width_mm')*72/25.4 if width_mm is not None else finite(height_mm,'height_mm')*72/25.4*aspect
            h=finite(height_mm,'height_mm')*72/25.4 if height_mm is not None else w/aspect
            if w<=0 or h<=0: raise ValueError('Physical export dimensions must be positive')
            resized=fitz.open()
            output_page=resized.new_page(width=w,height=h)
            output_page.show_pdf_page(output_page.rect,document,0,keep_proportion=True)
            data=resized.tobytes()
            resized.close()
        else:
            data=document.tobytes()
    with fitz.open(stream=data,filetype='pdf') as document:
        document.save(pdf)
        document[0].get_pixmap(dpi=int(dpi), alpha=False).save(png)
        page=document[0]
        write_json(source.with_suffix('.export.json'),{'source':source.name,'width_mm':page.rect.width*25.4/72,
            'height_mm':page.rect.height*25.4/72,'dpi':int(dpi),'color_space':'RGB',
            'font_records':[list(v) for v in page.get_fonts(full=True)],'aspect_preserved':True})
    return [str(pdf), str(png)]


def tiff_export(png, target, dpi=300):
    with Image.open(png) as image:
        image.convert('RGB').save(target, compression='tiff_lzw', dpi=(dpi,dpi))
    return str(target)


def office_pdf(source, directory, timeout=120):
    """Use an installed Office renderer with an isolated profile and exact input."""
    source, directory = Path(source).resolve(), Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / (source.stem+'.pdf')
    if target.exists():
        target.unlink()  # This function owns only this named generated preview.
    soffice = os.environ.get('SCIENCECRAFT_SOFFICE') or shutil.which('libreoffice') or shutil.which('soffice')
    if soffice:
        if os.name=='nt' and Path(soffice).with_suffix('.com').is_file():
            soffice=str(Path(soffice).with_suffix('.com'))
        with tempfile.TemporaryDirectory(prefix='sciencecraft-office-') as profile:
            result = subprocess.run([soffice, '-env:UserInstallation='+Path(profile).as_uri(),
                '--headless','--convert-to','pdf','--outdir',str(directory),str(source)],
                capture_output=True,text=True,timeout=timeout)
        if result.returncode or not target.is_file():
            raise RuntimeError('LibreOffice PDF conversion failed: '+result.stdout+result.stderr)
    elif os.name == 'nt':
        # PowerPoint COM exports the file itself; no synthetic slide preview.
        def quote(value):
            return "'"+str(value).replace("'","''")+"'"
        script = "$ErrorActionPreference='Stop'; $app=New-Object -ComObject PowerPoint.Application; "
        script += 'try { $deck=$app.Presentations.Open('+quote(source)+',-1,0,0); '
        script += '$deck.SaveAs('+quote(target)+',32); $deck.Close() } finally { $app.Quit() }'
        result = subprocess.run(['powershell','-NoProfile','-Command',script],capture_output=True,text=True,timeout=timeout)
        if result.returncode or not target.is_file():
            raise RuntimeError('PowerPoint PDF conversion failed: '+result.stderr)
    else:
        raise RuntimeError('Install LibreOffice or set SCIENCECRAFT_SOFFICE to render the actual PPTX')
    return [str(target), *pdf_pages(target,directory/(source.stem+'-pages'))]


def inspect_pdf(source):
    with fitz.open(source) as document:
        return {'pages':len(document), 'page_sizes':[[p.rect.width,p.rect.height] for p in document],
                'text_characters':[len(p.get_text()) for p in document]}
