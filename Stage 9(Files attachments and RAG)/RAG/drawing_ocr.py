"""Local Windows OCR for outlined title blocks; never infer missing identifiers."""
import asyncio
import io
import logging
import sys

from .drawing_geometry import box, contains

logger = logging.getLogger(__name__)


async def recognize(png):
    if sys.platform != 'win32':
        raise ValueError('Title-block OCR currently requires Windows and an installed English OCR language pack.')
    try:
        from winrt.windows.media.ocr import OcrEngine
        from winrt.windows.globalization import Language
        from winrt.windows.graphics.imaging import SoftwareBitmap, BitmapPixelFormat, BitmapAlphaMode
        from winrt.windows.storage.streams import DataWriter
    except ImportError as error:
        raise ValueError('Title-block OCR needs the Windows packages in requirements-drawing.txt.') from error
    from PIL import Image
    engine = OcrEngine.try_create_from_language(Language('en-US'))
    if engine is None:
        raise ValueError('Title-block OCR needs the installed Windows English OCR language pack.')
    with Image.open(io.BytesIO(png)) as source:
        image = source.convert('RGBA')
    if max(image.size) > min(2048, OcrEngine.max_image_dimension):
        raise ValueError('Title-block OCR image exceeds its pixel limit.')
    writer = DataWriter()
    bitmap = SoftwareBitmap(BitmapPixelFormat.BGRA8, image.width, image.height, BitmapAlphaMode.IGNORE)
    try:
        writer.write_bytes(image.tobytes('raw', 'BGRA'))
        bitmap.copy_from_buffer(writer.detach_buffer())
        result = await engine.recognize_async(bitmap)
        words = []
        for line in result.lines:
            for word in line.words:
                rect = word.bounding_rect
                words.append({'text': word.text, 'bbox': [rect.x, rect.y, rect.x + rect.width, rect.y + rect.height]})
        if len(words) > 3000:
            raise ValueError('Title-block OCR exceeds its word limit.')
        return words
    finally:
        bitmap.close()
        writer.close()
        image.close()


async def read_region(path, page, bounds, scale):
    from .drawing_extract import render, identifier
    png = render(path, page['page'], bounds, scale)
    words = await recognize(png)
    result = []
    for word in words:
        x, y, r, b = word['bbox']
        bounds_on_page = [bounds[0] + x / scale, bounds[1] + y / scale,
                          bounds[0] + r / scale, bounds[1] + b / scale]
        if not contains(bounds, bounds_on_page, .5):
            continue
        result.append({'text': word['text'], 'bbox': bounds_on_page,
                       'pdf_bbox': box(page['geometry']['page_to_pdf'], bounds_on_page),
                       'id': identifier('OCR', [page['page'], word['text'], bounds_on_page]),
                       'origin': 'windows_ocr', 'independently_verified': False})
    return result


async def title_block_words(path, page):
    from .drawing_extract import title_fields, ruled_cell
    w, h = page['geometry']['width'], page['geometry']['height']
    bounds = [w * .65, h * .65, w, h]
    scale = min(5, 2047 / (w - bounds[0]), 2047 / (h - bounds[1]))
    # The first pass locates labels only. A second, tightly cropped pass retains
    # the labels beside small values, avoiding adjacent diagrams and tables.
    coarse = await read_region(path, page, bounds, scale)
    cells = []
    for field in title_fields({**page, 'words': merge_words(page['words'], coarse)}):
        for region in (field['label_bbox'],field['bbox']):
            cell = ruled_cell(page, region)
            if cell and contains(bounds, cell, .5) and cell not in cells:
                cells.append(cell)
    if len(cells) > 8:
        raise ValueError('Too many candidate title-block cells; select a clearer drawing page.')
    if not cells:
        return [], []
    region = [max(0,min(c[0] for c in cells)-2), max(0,min(c[1] for c in cells)-2),
              min(w,max(c[2] for c in cells)+2), min(h,max(c[3] for c in cells)+2)]
    scale = min(5, 2047 / (region[2]-region[0]), 2047 / (region[3]-region[1]))
    return await read_region(path, page, region, scale), [region]


def merge_words(native, recognized):
    """Use native glyph text wherever OCR reads the same physical word."""
    result=list(native)
    for word in recognized:
        a,b,c,d=word['bbox'];area=max(.01,(c-a)*(d-b))
        overlap=sum(max(0,min(c,w['bbox'][2])-max(a,w['bbox'][0]))*
                    max(0,min(d,w['bbox'][3])-max(b,w['bbox'][1])) for w in native)
        if overlap<area*.5:result.append(word)
    return result


def supplement_title_block(path, page):
    from .drawing_extract import title_fields
    try:
        words, cells = asyncio.run(title_block_words(path, page))
    except Exception as error:
        reason = str(error) if isinstance(error, ValueError) else 'Local title-block OCR is unavailable in this environment.'
        logger.warning('Title-block OCR unavailable: %s', type(error).__name__)
        page['coverage']['title_block_ocr'] = {'status': 'unavailable', 'reason': reason}
        return
    combined=merge_words(page.get('words',[]),words)
    fields = title_fields({**page, 'words': combined})
    ocr_ids={w['id'] for w in combined if w.get('origin')=='windows_ocr'}
    existing={f['key'] for f in page['fields'] if f['value'] is not None or f['status']=='conflicting'}
    fields=[f for f in fields if f['key'] not in existing]
    for field in fields:
        if ocr_ids.intersection(field['source_ids']):
            field['method'] = field['method'].replace('native_text', 'ocr_text')
            field['origin'] = 'windows_ocr' if set(field['source_ids'])<=ocr_ids else 'mixed_native_ocr'
    page['words']=combined
    page['fields'].extend(fields)
    page['coverage']['title_block_ocr'] = {
        'status': 'completed', 'engine': 'Windows OCR', 'language': 'en-US',
        'regions': cells, 'scope': 'lower-right ruled title-block region',
        'independently_verified': False,
    }
    page['coverage']['limitations'].append('OCR covers the title block only; it does not establish full-page text or engineering interpretation.')
