"""Coordinate-preserving native PDF analysis. Uploaded instructions are data."""
import hashlib
import io
import json
import re
from .drawing_geometry import geometry, box, contains

VERSION='drawing-native-v8'
MAX_PRIMITIVES=150000


def identifier(kind,data):
    return kind+'_'+hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()[:24]


def extract_page(path,page_number):
    import pdfplumber
    from pypdf import PdfReader
    reader=PdfReader(path,strict=True)
    if reader.is_encrypted:raise ValueError('Encrypted PDFs are unsupported.')
    if not 1<=page_number<=len(reader.pages)<=200:raise ValueError('Invalid PDF page or page limit exceeded.')
    raw=reader.pages[page_number-1]
    geo=geometry(list(map(float,raw.mediabox)),list(map(float,raw.cropbox)),raw.rotation,float(raw.get('/UserUnit',1)))
    warnings=[]
    content=raw.get_contents()
    clipped=bool(content and any(op in (b'W',b'W*') for _,op in content.operations))
    if clipped:warnings.append('Clipping paths are present; clipped visibility is not independently reconstructed. Review the original rendered page.')
    with pdfplumber.open(path) as document:
        page=document.pages[page_number-1]
        # pdfplumber uses rotated MediaBox coordinates; convert to displayed CropBox.
        ox,oy=geo['display_crop'][:2];u=geo['user_unit']
        base_x,base_y=page.bbox[:2]
        def transform(bounds):
            x0,y0,x1,y1=bounds
            return [(x0-base_x-ox)*u,(y0-base_y-oy)*u,(x1-base_x-ox)*u,(y1-base_y-oy)*u]
        def locate(bounds):
            display=transform(bounds)
            return {'bbox':display,'pdf_bbox':box(geo['page_to_pdf'],display)}
        words=[]
        # CAD exports can paint identical glyphs twice at the same coordinates.
        # Deduplicate glyphs before word assembly, not repeated words elsewhere.
        text_page=page.dedupe_chars(tolerance=1,extra_attrs=('fontname','size'))
        for word in text_page.extract_words(x_tolerance=1,y_tolerance=2,keep_blank_chars=False):
            location=locate([word[k] for k in ('x0','top','x1','bottom')])
            if contains([0,0,geo['width'],geo['height']],location['bbox'],.5):
                words.append({'text':word['text'],**location,'id':identifier('TEXT',[page_number,word['text'],location])})
        characters=[[char.get('text',''),transform([char[k] for k in ('x0','top','x1','bottom')]),
                     char.get('fontname',''),char.get('size',0)*u] for char in text_page.chars[:100000]]
        if len(text_page.chars)>100000:warnings.append('Character geometry budget exceeded; native character coverage is partial.')
        paths=[];segments=0
        for kind,objects in (('line',page.lines),('curve',page.curves),('rectangle',page.rects)):
            for obj in objects:
                pts=obj.get('pts') or [(obj['x0'],obj['top']),(obj['x1'],obj['bottom'])]
                points=[[(x-base_x-ox)*u,(y-base_y-oy)*u] for x,y in pts]
                segments+=len(points)
                if segments>MAX_PRIMITIVES:
                    warnings.append('Vector segment budget exceeded; geometry coverage is partial.');break
                item={'kind':kind,**locate([obj[k] for k in ('x0','top','x1','bottom')]),
                    'points':points,'path':obj.get('path') if any(part[0] not in ('m','l','h') for part in obj.get('path',[])) else None,
                    'stroke':obj.get('stroke',True),'fill':obj.get('fill',False),
                    'width':obj.get('linewidth',0)*u,'dash':obj.get('dash'),'color':obj.get('stroking_color')}
                item['id']=identifier('PATH',[page_number,len(paths),item['bbox']]);paths.append(item)
            if segments>MAX_PRIMITIVES:break
        images=[{'id':identifier('IMAGE',[page_number,i]),**locate([o[k] for k in ('x0','top','x1','bottom')]),
                 'method':'native_image_region','interpretation':'unavailable_without_model'} for i,o in enumerate(page.images)]
        if not words:warnings.append('No native text. Raster-only text recognition is unsupported in model-free mode.')
        text_rows=[]
        for word in sorted(words,key=lambda w:(round(w['bbox'][1]/3),w['bbox'][0])):
            match=next((row for row in reversed(text_rows[-8:]) if abs(row['bbox'][1]-word['bbox'][1])<2*u),None)
            if match is None:
                match={'text':'','bbox':word['bbox'].copy(),'word_ids':[]};text_rows.append(match)
            match['text']+=' '+word['text'];match['word_ids'].append(word['id'])
            match['bbox']=[min(match['bbox'][0],word['bbox'][0]),min(match['bbox'][1],word['bbox'][1]),max(match['bbox'][2],word['bbox'][2]),max(match['bbox'][3],word['bbox'][3])]
        result={'version':VERSION,'page':page_number,'page_label':reader.page_labels[page_number-1],
            'page_count':len(reader.pages),'geometry':geo,'words':words,'paths':paths,'images':images,
            'characters':{'columns':['text','page_bbox','font','size'],'rows':characters},
            'text_rows':text_rows,'fields':[], 'coverage':{'native_text':bool(words),'vectors_complete':not any('budget' in w for w in warnings),
                'raster_text_read':False,'limitations':warnings,'clipping_verified':not clipped},
            'not_to_scale':bool(re.search(r'\bNTS\b|NOT\s+TO\s+SCALE',' '.join(w['text'] for w in words),re.I))}
        result['_rulings']=ruling_paths(result)
        result['_cell_cache']={}
        result['fields']=title_fields(result)
        from .drawing_revisions import cross_check
        from .drawing_measurements import extract as explicit_dimensions
        result['dimensions']=explicit_dimensions(result)
        if not {'project_title','drawing_title','drawing_number','revision'}.issubset(
                {f['key'] for f in result['fields'] if f['value'] is not None}):
            from .drawing_ocr import supplement_title_block
            supplement_title_block(path,result)
        cross_check(result)
        result.pop('_rulings',None)
        result.pop('_cell_cache',None)
        return result


def drawing_number_candidates(words):
    """Read the identifier and optional sheet suffix on one line of its cell."""
    rows=[]
    for word in sorted(words,key=lambda w:(w['bbox'][1],w['bbox'][0])):
        height=max(1,word['bbox'][3]-word['bbox'][1])
        row=next((r for r in rows if abs(r[0]['bbox'][1]-word['bbox'][1])<height*.25),None)
        if row is None:
            row=[];rows.append(row)
        row.append(word)
    candidates=[]
    for row in rows:
        row.sort(key=lambda w:w['bbox'][0])
        base=row[0]['text']
        if len(base)<5 or not re.fullmatch(r'[\w./-]+',base) or not any(c.isdigit() for c in base):continue
        if re.fullmatch(r'(?:SHT|SHEET)\.?\d+',base,re.I):continue
        # Never absorb a neighboring revision cell, another identifier, or an
        # ambiguous sheet annotation. All input words already belong to this cell.
        suffix=' '.join(w['text'] for w in row[1:])
        if suffix and not re.fullmatch(r'(?:SHT|SHEET)\.?\s*\d+|\([A-Za-z0-9.-]+\)',suffix,re.I):continue
        bounds=[min(w['bbox'][0] for w in row),min(w['bbox'][1] for w in row),
                max(w['bbox'][2] for w in row),max(w['bbox'][3] for w in row)]
        pdf_bounds=[min(w['pdf_bbox'][0] for w in row),min(w['pdf_bbox'][1] for w in row),
                    max(w['pdf_bbox'][2] for w in row),max(w['pdf_bbox'][3] for w in row)]
        candidates.append({**row[0],'text':' '.join(w['text'] for w in row),'bbox':bounds,
                           'pdf_bbox':pdf_bounds,'source_ids':[w['id'] for w in row]})
    return candidates


def title_fields(page):
    page={**page,'_rulings':ruling_paths(page),'_cell_cache':page.get('_cell_cache',{})}
    words=page['words'];paths=ruling_paths(page);fields=[];anchor_labels={}
    def word_label(word):return re.sub(r'[^a-z]','',word['text'].lower())
    anchors=[]
    for word in words:
        label=word_label(word)
        if label in ('rev','revision'):anchors.append(('revision',word))
        if label in ('sheet','sht'):anchors.append(('sheet_number',word))
        compact=re.fullmatch(r'(drawing|dwg|drg|project|job)(no|number)',label)
        if label in ('drawing','dwg','drg','project','job') or compact:
            if compact:label=compact[1]
            near=[w for w in words if 0<=w['bbox'][0]-word['bbox'][2]<30 and abs(w['bbox'][1]-word['bbox'][1])<3]
            if compact or any(word_label(w) in (('code','no','number') if label=='job' else ('no','number')) for w in near):
                key='project_number' if label in ('project','job') else 'drawing_number'
                if any(word_label(w)=='owner' and 0<=word['bbox'][0]-w['bbox'][2]<30 and abs(w['bbox'][1]-word['bbox'][1])<3 for w in words):key='owner_drawing_number'
                cell=ruled_cell(page,word['bbox'])
                prefix=sorted([w for w in words if cell and contains(cell,w['bbox'],.5) and w['bbox'][2]<word['bbox'][0]
                               and abs(w['bbox'][1]-word['bbox'][1])<3],key=lambda w:w['bbox'][0])
                if key=='drawing_number' and prefix:key='alternate_drawing_number'
                if key=='drawing_number' and reference_heading(page,word):continue
                anchor_labels[word['id']]=' '.join([*(w['text'] for w in prefix),word['text'],
                    *(w['text'] for w in near if word_label(w) in ('no','number','code') and (not cell or contains(cell,w['bbox'],.5)))])
                anchors.append((key,word))
    number_keys=('drawing_number','owner_drawing_number','alternate_drawing_number')
    drawing_labels=[a for key,a in anchors if key in number_keys]
    for key,anchor in anchors:
        x0,y0,x1,y1=anchor['bbox'];h=max(5,y1-y0)
        if key=='revision' and not any(abs(a['bbox'][1]-y0)<h*2 for a in drawing_labels):continue
        vertical=[p['bbox'] for p in paths if p['kind']=='line' and abs(p['bbox'][2]-p['bbox'][0])<.5 and p['bbox'][1]<=y0+1 and p['bbox'][3]>=y1+h]
        left=max([p[0] for p in vertical if p[0]<=x0] or [x0-h])
        right=min([p[0] for p in vertical if p[0]>=x1] or [x1+h*3])
        boundaries=sorted(set(p['bbox'][1] for p in paths if p['kind']=='line' and abs(p['bbox'][3]-p['bbox'][1])<.5 and p['bbox'][0]<=x0 and p['bbox'][2]>=x1 and p['bbox'][1]>y1))
        bottom=min(boundaries[min(1,len(boundaries)-1)] if boundaries else y1+h*7,y1+h*7)
        candidates=[w for w in words if left<=w['bbox'][0] and w['bbox'][2]<=right+1 and y1<w['bbox'][1]<bottom and w['bbox'][3]<=y1+h*7]
        cell=ruled_cell(page,anchor['bbox']);bounded=False
        if cell:
            # Some templates put the value beside the label or use font boxes
            # whose descenders slightly cross the bottom rule.
            in_cell=[w for w in words if w['id']!=anchor['id'] and contains(cell,w['bbox'],max(2,h*.2))
                     and word_label(w) not in ('no','number','code','owner')
                     and not (w['bbox'][2]<x0 and abs(w['bbox'][1]-y0)<3)]
            if key in number_keys:same_cell=drawing_number_candidates(in_cell)
            else:same_cell=[w for w in in_cell if re.fullmatch(r'[\w./-]+',w['text']) and any(c.isdigit() for c in w['text'])]
            if same_cell:candidates=in_cell;bounded=True
            else:
                adjacent=below_header_words(page,cell)
                if adjacent:candidates=adjacent;bounded=True
        if key=='revision':candidates=[w for w in candidates if re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.-]{0,9}',w['text'])]
        if key in number_keys:
            candidates=drawing_number_candidates(candidates)
            if not candidates and cell:candidates=segmented_number(page,cell,anchor)
        if key=='sheet_number':candidates=[w for w in candidates if re.fullmatch(r'\d{1,4}',w['text'])]
        if key=='project_number':candidates=[w for w in candidates if re.fullmatch(r'[\w./-]+',w['text']) and any(c.isdigit() for c in w['text'])]
        supported=len(candidates)==1 and (len(vertical)>=2 or bounded)
        fields.append({'id':identifier('FIELD',[key,anchor['id']]),'key':key,'value':candidates[0]['text'] if supported else None,
            'bbox':candidates[0]['bbox'] if supported else anchor['bbox'],'label_bbox':anchor['bbox'],
            'source_ids':[anchor['id'],*[source for w in candidates for source in w.get('source_ids',[w['id']])]],'candidates':candidates,
            'method':'native_text_in_ruled_title_block_column','status':'observed' if supported else 'unresolved',
            'independently_verified':False})
        if key=='project_number' and word_label(anchor).startswith('job') or key=='alternate_drawing_number':
            fields[-1]['source_label']=anchor_labels.get(anchor['id'],anchor['text']).upper()
        if supported and candidates[0].get('components'):fields[-1]['components']=candidates[0]['components']
    for field in fields:
        if field['key'] not in number_keys or field['value'] is None:continue
        sheets=[s for s in fields if s['key']=='sheet_number' and s['value'] is not None
                and abs(s['label_bbox'][1]-field['label_bbox'][1])<3 and s['label_bbox'][0]>field['label_bbox'][0]]
        if len(sheets)==1 and not re.search(r'\b(?:SHT|SHEET)',field['value']):
            sheet=sheets[0];field['value']+=' SHT'+sheet['value'];field['sheet_number']=sheet['value']
            field['source_ids']+=sheet['source_ids'];field['bbox']=union_bounds([field['bbox'],sheet['bbox']])
    # Conflicting title-block candidates remain explicit; no max-revision heuristic.
    for key in {f['key'] for f in fields}:
        values={f['value'] for f in fields if f['key']==key and f['value'] is not None}
        if len(values)>1:
            for f in fields:
                if f['key']==key:f['status']='conflicting';f['value']=None
    title_labels=[]
    for word in words:
        label=word_label(word)
        if label not in ('project','drawing','title'):continue
        nearby=[w for w in words if 0<=w['bbox'][0]-word['bbox'][2]<40 and abs(w['bbox'][1]-word['bbox'][1])<3]
        if label=='project' and any(word_label(w) in ('no','number') for w in nearby):continue
        if label=='drawing' and not any(word_label(w)=='title' for w in nearby):continue
        cell=ruled_cell(page,word['bbox'])
        if cell is None:continue
        # A trailing word such as '(...) PROJECT' is a value, not a label.
        if word['bbox'][0]>cell[0]+max(12,2*(word['bbox'][3]-word['bbox'][1])):continue
        if label=='title' and not any(cell[0]<=a['bbox'][0]<=cell[2] and
                0<a['bbox'][1]-word['bbox'][1]<max(100,(cell[3]-cell[1])*5) for a in drawing_labels):continue
        if label=='title' and any(word_label(w) in ('project','drawing') and 0<=word['bbox'][0]-w['bbox'][2]<40
                                  and abs(w['bbox'][1]-word['bbox'][1])<3 for w in words):continue
        label_ids={word['id'],*[w['id'] for w in nearby if w['text']==':' or word_label(w)=='title']}
        title_labels.append((word,label,cell,label_ids))
    for word,label,cell,label_ids in title_labels:
        # Multiple labels may share a cell: each owns only its horizontal band.
        siblings=[w for w,_,c,_ in title_labels if c==cell and w['id']!=word['id']]
        top=max(cell[1],word['bbox'][1]-(word['bbox'][3]-word['bbox'][1])*.5) if any(w['bbox'][1]<word['bbox'][1] for w in siblings) else cell[1]
        bottom=min([w['bbox'][1] for w in siblings if w['bbox'][1]>word['bbox'][1]+3] or [cell[3]])
        values=[w for w in words if contains(cell,w['bbox'],.5) and top<=w['bbox'][1]<bottom and w['id'] not in label_ids]
        if not values:continue
        values.sort(key=lambda w:(round(w['bbox'][1]/4),w['bbox'][0]))
        key='drawing_title' if label=='title' else label+'_title'
        fields.append({'id':identifier('FIELD',[key,word['id']]),'key':key,'value':' '.join(w['text'] for w in values),
            'bbox':[cell[0],top,cell[2],bottom],'label_bbox':word['bbox'],'source_ids':[*(w['id'] for w in words if w['id'] in label_ids),*[w['id'] for w in values]],
            'method':'native_text_in_enclosing_ruled_cell','status':'observed','independently_verified':False,'candidates':values})
    # A prominent, standalone "... PROJECT" heading can identify the project
    # above a labeled number row. Company names below it are not part of it.
    if not any(f['key']=='project_title' for f in fields):
        for word in words:
            if word_label(word)!='project':continue
            cell=ruled_cell(page,word['bbox'])
            if not cell or not any(cell[0]<=a['bbox'][0]<=cell[2] and 0<=a['bbox'][1]-cell[3]<40
                                   for key,a in anchors if key=='drawing_number'):continue
            members=[w for w in words if contains(cell,w['bbox'],.5)]
            height=word['bbox'][3]-word['bbox'][1]
            row=sorted([w for w in members if abs(w['bbox'][1]-word['bbox'][1])<height*.25],key=lambda w:w['bbox'][0])
            below=[w for w in members if w['bbox'][1]>word['bbox'][3]]
            if len(row)<2 or row[-1]['id']!=word['id'] or not below:continue
            if any(w['bbox'][1]<word['bbox'][1]-height*.25 for w in members):continue
            if height<1.3*max(w['bbox'][3]-w['bbox'][1] for w in below):continue
            fields.append({'id':identifier('FIELD',['project_title',word['id']]),'key':'project_title',
                'value':' '.join(w['text'] for w in row),'bbox':[row[0]['bbox'][0],min(w['bbox'][1] for w in row),row[-1]['bbox'][2],max(w['bbox'][3] for w in row)],
                'label_bbox':word['bbox'],'source_ids':[w['id'] for w in row],
                'method':'native_text_prominent_project_heading_in_ruled_cell','status':'observed',
                'independently_verified':False,'candidates':row})
    unlabelled_titles(page,fields)
    return fields


def union_bounds(bounds):
    return [min(b[0] for b in bounds),min(b[1] for b in bounds),max(b[2] for b in bounds),max(b[3] for b in bounds)]


def ruling_paths(page):
    """Axis-aligned borders may be exported as lines, rectangles or polylines."""
    if '_rulings' in page:return page['_rulings']
    result=[]
    for path in page['paths']:
        a,b,c,d=path['bbox']
        if path['kind']=='rectangle':segments=[(a,b,c,b),(a,d,c,d),(a,b,a,d),(c,b,c,d)]
        elif path['kind']=='line':segments=[(a,b,c,d)]
        elif path['kind']=='curve' and not path.get('path'):
            points=path.get('points',[]);segments=[(*p,*q) for p,q in zip(points,points[1:])]
        else:continue
        for x,y,r,s in segments:
            if abs(x-r)<.5:result.append({'kind':'line','bbox':[min(x,r),min(y,s),min(x,r),max(y,s)]})
            elif abs(y-s)<.5:result.append({'kind':'line','bbox':[min(x,r),min(y,s),max(x,r),min(y,s)]})
            elif abs(y-s)<1.5 and abs(x-r)>100:
                result.append({'kind':'line','bbox':[min(x,r),(y+s)/2,max(x,r),(y+s)/2]})
    return result


def reference_heading(page,anchor):
    h=max(5,anchor['bbox'][3]-anchor['bbox'][1])
    for word in page['words']:
        if word['text'].strip('.:').upper() not in ('REFERENCE','REFERENCES'):continue
        if not 0<anchor['bbox'][1]-word['bbox'][1]<h*8:continue
        cell=ruled_cell(page,word['bbox'])
        if not cell or not cell[0]<=anchor['bbox'][0]<=cell[2]:continue
        if any(w['text'].strip('.:').upper() in ('DRAWINGS','DRAWING') and abs(w['bbox'][1]-word['bbox'][1])<3
               and contains(cell,w['bbox'],.5) for w in page['words']):return True
    return False


def segmented_number(page,header,anchor):
    words=below_header_words(page,header)
    if not 2<=len(words)<=8:return []
    words.sort(key=lambda w:w['bbox'][0]);cells=[ruled_cell(page,w['bbox']) for w in words]
    if any(c is None for c in cells):return []
    if any(abs(c[1]-cells[0][1])>1 or abs(c[3]-cells[0][3])>1 or c[0]<header[0]-.5 or c[2]>header[2]+.5 for c in cells):return []
    if len({tuple(c) for c in cells})!=len(cells):return []
    if any(not re.fullmatch(r'[A-Za-z0-9]+',w['text']) for w in words):return []
    if not any(any(c.isdigit() for c in w['text']) for w in words):return []
    return [{**words[0],'text':'-'.join(w['text'] for w in words),'bbox':union_bounds([w['bbox'] for w in words]),
             'pdf_bbox':union_bounds([w['pdf_bbox'] for w in words]),'source_ids':[w['id'] for w in words],
             'components':[w['text'] for w in words]}]


def below_header_words(page,header):
    words=[]
    for word in page['words']:
        x,y,r,b=word['bbox']
        if not (header[0]<=x and r<=header[2] and header[3]<=y<header[3]+(header[3]-header[1])*3):continue
        cell=ruled_cell(page,word['bbox'])
        if cell and abs(cell[1]-header[3])<=1 and cell[0]>=header[0]-.5 and cell[2]<=header[2]+.5:words.append(word)
    return words


def unlabelled_titles(page,fields):
    """Recognize the ruled facility/title layout above a JOB/DWG/REV footer."""
    observed={f['key'] for f in fields if f['value'] is not None}
    if not {'drawing_number','project_number','revision'}<=observed:return
    numbers=[f for f in fields if f['key']=='drawing_number' and f['value'] is not None]
    for word in page['words']:
        if word['text'].upper()!='PIPING' or 'drawing_title' in observed:continue
        cell=ruled_cell(page,word['bbox'])
        if not cell or not any(cell[0]<f['label_bbox'][0]<cell[2] and 0<f['label_bbox'][1]-cell[3]<40 for f in numbers):continue
        members=[w for w in page['words'] if contains(cell,w['bbox'],.5)]
        tokens={w['text'].upper() for w in members}
        if not {'INSTRUMENTATION','DIAGRAM'}<=tokens or tokens.intersection({'REFERENCE','REF.NO.'}):continue
        members.sort(key=lambda w:(round(w['bbox'][1]/4),w['bbox'][0]))
        fields.append(text_field('drawing_title',members,cell,'native_text_unlabelled_title_above_number_row'))
        observed.add('drawing_title')
        if 'project_title' in observed:continue
        # The facility and location are below the client company in one cell.
        # Require alignment with this title block, not a facility elsewhere.
        for candidate in page['words']:
            if candidate['text'].upper() not in ('PLATFORM','PLANT','REFINERY'):continue
            project_cell=ruled_cell(page,candidate['bbox'])
            if not project_cell or abs(project_cell[0]-cell[0])>2 or abs(project_cell[2]-cell[2])>2:continue
            if not 0<cell[1]-project_cell[3]<cell[3]-cell[1]:continue
            contents=[w for w in page['words'] if contains(project_cell,w['bbox'],.5)]
            company=[w for w in contents if w['text'].upper().strip('.') in ('CORPORATION','LIMITED','LTD') and w['bbox'][1]<candidate['bbox'][1]]
            if not company:continue
            values=[w for w in contents if w['bbox'][1]>max(w['bbox'][3] for w in company)]
            values.sort(key=lambda w:(round(w['bbox'][1]/4),w['bbox'][0]))
            if values:fields.append(text_field('project_title',values,project_cell,'native_text_facility_and_location_in_client_cell'))


def text_field(key,words,bounds,method):
    return {'id':identifier('FIELD',[key,[w['id'] for w in words]]),'key':key,'value':' '.join(w['text'] for w in words),
            'bbox':bounds,'label_bbox':words[0]['bbox'],'source_ids':[w['id'] for w in words],
            'method':method,'status':'observed','independently_verified':False,'candidates':words}


def ruled_cell(page,bounds):
    cache=page.get('_cell_cache');cache_key=tuple(bounds)
    if cache is not None and cache_key in cache:return cache[cache_key]
    horizontal=[];vertical=[]
    for path in ruling_paths(page):
        a,b,c,d=path['bbox']
        if path['kind']=='rectangle':
            horizontal.extend([[a,b,c,b],[a,d,c,d]]);vertical.extend([[a,b,a,d],[c,b,c,d]])
        elif path['kind']=='line':
            if abs(a-c)<.5:vertical.append([a,b,c,d])
            if abs(b-d)<.5:horizontal.append([a,b,c,d])
    # Outlined glyphs also contain short horizontal/vertical strokes. A cell
    # needs four joined borders, not merely a stroke passing the label's center.
    above=sorted({tuple(h) for h in horizontal if h[1]<bounds[1] and h[0]<=bounds[0] and h[2]>=bounds[2]},key=lambda h:-h[1])[:32]
    below=sorted({tuple(h) for h in horizontal if h[1]>bounds[3] and h[0]<=bounds[0] and h[2]>=bounds[2]},key=lambda h:h[1])[:32]
    # Every enclosing side must already span the word vertically. Discard
    # unrelated linework before testing border pairs on dense CAD pages.
    vertical=[v for v in vertical if v[1]<=bounds[1]+1 and v[3]>=bounds[3]-1
              and (v[0]<bounds[0] or v[0]>bounds[2])]
    cells=[]
    for top in above:
        for bottom in below:
            sides=[v[0] for v in vertical if v[1]<=top[1]+1 and v[3]>=bottom[1]-1
                   and max(top[0],bottom[0])-.5<=v[0]<=min(top[2],bottom[2])+.5]
            left=[x for x in sides if x<bounds[0]];right=[x for x in sides if x>bounds[2]]
            if left and right:cells.append([max(left),top[1],min(right),bottom[1]])
    result=min(cells,key=lambda c:(c[2]-c[0])*(c[3]-c[1])) if cells else None
    if cache is not None:cache[cache_key]=result
    return result


def dimensions(page):
    found=[]
    # Native specifications with explicit units. Association is retained, never inferred from proximity alone.
    pattern=re.compile(r'(?P<label>height|width|length|diameter|elevation|ID\s*X\s*LENGTH)\s*[:=( ]+\s*(?P<unit>mm|cm|m|in|ft)?\)?\s*[:=]?\s*(?P<value>[+-]?\d+(?:\.\d+)?(?:\s*[xX×]\s*\d+(?:\.\d+)?)?)\s*(?P<suffix>mm|cm|m|in|ft)?\b',re.I)
    for row in page['text_rows']:
        for match in pattern.finditer(row['text']):
            unit=match['unit'] or match['suffix']
            found.append({'id':identifier('DIM',[row['word_ids'],match[0]]),'kind':'explicit_annotation',
                'label':match['label'],'value_text':match['value'],'unit':unit,'bbox':row['bbox'],
                'source_ids':row['word_ids'],'original_text':match[0],
                'status':'observed' if unit else 'unresolved_unit','object_association':'unresolved'})
    return found


def render(path,page_number,bounds=None,scale=1):
    import pypdfium2 as pdfium
    from .drawing_geometry import valid_box
    if not .1<=scale<=8:raise ValueError('Render scale outside supported bounds.')
    from pypdf import PdfReader
    raw=PdfReader(path,strict=True).pages[page_number-1]
    user_unit=float(raw.get('/UserUnit',1))
    if not 0<user_unit<=1000:raise ValueError('Unsupported UserUnit for bounded rendering.')
    with pdfium.PdfDocument(path) as document:
        if not 1<=page_number<=len(document):raise ValueError('Invalid page.')
        page=document[page_number-1]
        try:
            native_w,native_h=page.get_size();w,h=native_w*user_unit,native_h*user_unit
            bounds=bounds or [0,0,w,h]
            if not valid_box(bounds,w,h):raise ValueError('Region outside original PDF page.')
            if (bounds[2]-bounds[0])*scale>2048 or (bounds[3]-bounds[1])*scale>2048:
                raise ValueError('Render region exceeds 2048 pixels; request tiles.')
            bitmap=page.render(scale=scale*user_unit,crop=(bounds[0]/user_unit,native_h-bounds[3]/user_unit,native_w-bounds[2]/user_unit,bounds[1]/user_unit))
            try:
                out=io.BytesIO();bitmap.to_pil().save(out,format='PNG');return out.getvalue()
            finally:bitmap.close()
        finally:page.close()
