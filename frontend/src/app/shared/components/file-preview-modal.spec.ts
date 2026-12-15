import { TestBed } from '@angular/core/testing';
import JSZip from 'jszip';

import { FilePreviewModalComponent } from './file-preview-modal.component';

async function buildMinimalDocxFile(text: string): Promise<File> {
  const zip = new JSZip();
  zip.file(
    '[Content_Types].xml',
    '<?xml version="1.0" encoding="UTF-8"?>' +
      '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">' +
      '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>' +
      '<Default Extension="xml" ContentType="application/xml"/>' +
      '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>' +
      '</Types>',
  );
  zip.file(
    '_rels/.rels',
    '<?xml version="1.0" encoding="UTF-8"?>' +
      '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
      '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>' +
      '</Relationships>',
  );
  zip.file(
    'word/document.xml',
    '<?xml version="1.0" encoding="UTF-8"?>' +
      '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">' +
      `<w:body><w:p><w:r><w:t>${text}</w:t></w:r></w:p></w:body></w:document>`,
  );
  const bytes = await zip.generateAsync({ type: 'uint8array' });
  const copy = new Uint8Array(bytes.byteLength);
  copy.set(bytes);
  return new File([copy.buffer], 'Evaluación I. 2.docx', {
    type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  });
}

describe('FilePreviewModalComponent', () => {
  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [FilePreviewModalComponent],
    }).compileComponents();
  });

  it('renders .docx preview in sandboxed iframe using mammoth browser bundle', async () => {
    const docxFile = await buildMinimalDocxFile('Topología Redes I UCB');
    const fixture = TestBed.createComponent(FilePreviewModalComponent);
    fixture.componentRef.setInput('file', docxFile);
    fixture.detectChanges();

    // Wait for async mammoth conversion to resolve
    for (let i = 0; i < 20; i++) {
      await new Promise((r) => setTimeout(r, 25));
      fixture.detectChanges();
      const iframe = (fixture.nativeElement as HTMLElement).querySelector('iframe.pdf-frame');
      if (iframe) break;
    }

    const iframe = (fixture.nativeElement as HTMLElement).querySelector(
      'iframe.pdf-frame',
    ) as HTMLIFrameElement | null;
    expect(iframe).not.toBeNull();
    expect(iframe?.getAttribute('sandbox')).toBe('');
    expect(iframe?.getAttribute('srcdoc') ?? '').toContain('Topología Redes I UCB');
  });
});
