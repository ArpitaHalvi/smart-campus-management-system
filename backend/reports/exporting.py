"""
CSV and PDF output shared by every report (M4-58 / M4-59).

The PDF writer is deliberately tiny and dependency-free: a titled, paginated,
landscape A4 table in Helvetica. Pick the format with ?export_format=csv|pdf
(not ?format=, which Django REST framework reserves for content negotiation).
"""
import csv
from datetime import datetime

from django.http import HttpResponse
from rest_framework.exceptions import ValidationError

PAGE_W, PAGE_H = 842, 595  # A4 landscape, in points
MARGIN = 36
ROW_H = 16
FONT = 8


def csv_safe(value):
    """Stop spreadsheet formula injection from user-entered text."""
    text = '' if value is None else str(value)
    if text.startswith(('=', '+', '-', '@', '\t', '\r')):
        return "'" + text
    return text


def export_format(params):
    fmt = (params.get('export_format') or 'csv').lower()
    if fmt not in ('csv', 'pdf'):
        raise ValidationError({'export_format': 'Choose csv or pdf.'})
    return fmt


def tabular_response(request, filename, title, headers, rows):
    """Return the rows as a CSV or PDF download, chosen by ?export_format=."""
    rows = [[csv_safe(v) for v in row] for row in rows]
    if export_format(request.query_params) == 'pdf':
        response = HttpResponse(build_pdf(title, headers, rows), content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="{filename}.pdf"'
        return response
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="{filename}.csv"'
    response.write('\ufeff')
    writer = csv.writer(response)
    writer.writerow(headers)
    writer.writerows(rows)
    return response


def _escape(text):
    text = text.encode('latin-1', 'replace').decode('latin-1')
    return text.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')


def _clip(text, width):
    """Helvetica averages ~0.5em per character; cut to fit the column."""
    limit = max(3, int(width / (FONT * 0.5)))
    text = ' '.join(str(text).split())
    return text if len(text) <= limit else text[:limit - 1] + '...'


def build_pdf(title, headers, rows):
    usable = PAGE_W - 2 * MARGIN
    # Column widths proportional to the longest value (capped), so short columns stay narrow.
    weights = []
    for i, header in enumerate(headers):
        longest = max([len(str(header))] + [len(str(r[i])) for r in rows[:200]] or [1])
        weights.append(min(max(longest, 4), 32))
    total = sum(weights)
    widths = [usable * w / total for w in weights]

    per_page = int((PAGE_H - 2 * MARGIN - 40) / ROW_H) - 1
    chunks = [rows[i:i + per_page] for i in range(0, len(rows), per_page)] or [[]]
    stamp = datetime.now().strftime('%Y-%m-%d %H:%M')

    pages = []
    for number, chunk in enumerate(chunks, 1):
        ops = ['BT /F1 13 Tf %d %d Td (%s) Tj ET' % (MARGIN, PAGE_H - MARGIN, _escape(title))]
        ops.append('BT /F1 8 Tf %d %d Td (%s) Tj ET' % (
            MARGIN, PAGE_H - MARGIN - 14, _escape(f'Generated {stamp}  |  {len(rows)} row(s)  |  Page {number} of {len(chunks)}')))
        y = PAGE_H - MARGIN - 40
        for kind, values in [('head', headers)] + [('row', r) for r in chunk]:
            x = MARGIN
            if kind == 'head':
                ops.append('0.9 g %d %d %d %d re f 0 g' % (MARGIN, y - 4, usable, ROW_H))
            for value, width in zip(values, widths):
                ops.append('BT /%s %d Tf %.1f %d Td (%s) Tj ET' % (
                    'F2' if kind == 'head' else 'F1', FONT, x + 2, y, _escape(_clip(value, width - 4))))
                x += width
            y -= ROW_H
        if not chunk:
            ops.append('BT /F1 9 Tf %d %d Td (No records.) Tj ET' % (MARGIN, y))
        pages.append('\n'.join(ops))

    objects = []  # 1-indexed PDF objects as bytes

    def add(body):
        objects.append(body.encode('latin-1') if isinstance(body, str) else body)
        return len(objects)

    add('<< /Type /Catalog /Pages 2 0 R >>')  # 1
    kids = ' '.join(f'{5 + 2 * i} 0 R' for i in range(len(pages)))
    add(f'<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>')  # 2
    add('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>')  # 3
    add('<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>')  # 4
    for i, content in enumerate(pages):
        page_id = 5 + 2 * i
        add(f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_W} {PAGE_H}] '
            f'/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {page_id + 1} 0 R >>')
        data = content.encode('latin-1', 'replace')
        add(b'<< /Length %d >>\nstream\n' % len(data) + data + b'\nendstream')

    out = bytearray(b'%PDF-1.4\n')
    offsets = []
    for n, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b'%d 0 obj\n' % n + body + b'\nendobj\n'
    xref = len(out)
    out += b'xref\n0 %d\n0000000000 65535 f \n' % (len(objects) + 1)
    for off in offsets:
        out += b'%010d 00000 n \n' % off
    out += b'trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n' % (len(objects) + 1, xref)
    return bytes(out)
