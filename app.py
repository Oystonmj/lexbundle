import os
import io
import fitz  # PyMuPDF
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from werkzeug.utils import secure_filename

app = Flask(__name__)
CORS(app)

# Render.com has an ephemeral file system. We use /tmp for temporary storage.
UPLOAD_FOLDER = '/tmp/lexbundle_uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# --- HELPER: Create Blue Divider Page ---
def create_divider_page(text):
    doc = fitz.open()
    page = doc.new_page()  # Default A4
    
    # Draw Blue Background
    shape = page.new_shape()
    shape.draw_rect(page.rect)
    shape.finish(color=(0, 0, 0.5), fill=(0.1, 0.2, 0.5)) # Dark Blue
    shape.commit()

    # Write Text (Centered, White)
    rect = fitz.Rect(0, page.rect.height / 2 - 50, page.rect.width, page.rect.height / 2 + 50)
    page.insert_textbox(rect, text, fontsize=24, color=(1, 1, 1), align=1, fontname="Helvetica-Bold")
    
    return doc

# --- ROUTE 1: Serve the Frontend (The Website) ---
@app.route('/')
def home():
    return send_file('index.html')

# --- ROUTE 2: Upload Document ---
@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400
    file = request.files['file']
    filename = secure_filename(file.filename)
    save_path = os.path.join(UPLOAD_FOLDER, filename)
    file.save(save_path)
    
    try:
        # Open to count pages
        doc = fitz.open(save_path)
        pages = doc.page_count
        doc.close()
        return jsonify({'name': filename, 'server_path': save_path, 'pages': pages})
    except:
        return jsonify({'error': 'Invalid file'}), 500

# --- ROUTE 3: Generate Final Bundle ---
@app.route('/generate-bundle', methods=['POST'])
def generate_bundle():
    data = request.json
    items = data.get('items') # List of objects {type, path, name}
    
    final_pdf = fitz.open()
    
    # 1. ASSEMBLY
    for item in items:
        if item['type'] == 'divider':
            div_doc = create_divider_page(item['name'])
            final_pdf.insert_pdf(div_doc)
            div_doc.close()
        elif item['type'] == 'file':
            try:
                doc = fitz.open(item['path'])
                final_pdf.insert_pdf(doc)
                doc.close()
            except:
                print(f"Failed to process {item['path']}")

    # 2. PAGINATION (Bates Stamping)
    for i, page in enumerate(final_pdf):
        page_num = i + 1
        
        # Draw Footer Line
        shape = page.new_shape()
        shape.draw_line(fitz.Point(50, 800), fitz.Point(545, 800))
        shape.finish(color=(0,0,0), width=0.5)
        shape.commit()
        
        # Page Number (Bottom Right)
        page.insert_text(fitz.Point(500, 820), f"Page {page_num}", fontsize=12, fontname="Helvetica")
        
        # Case Ref (Bottom Left)
        page.insert_text(fitz.Point(50, 820), "Jaffray v Britannia - Hearing Bundle", fontsize=8, color=(0.5, 0.5, 0.5))

    # 3. EXPORT TO RAM
    output_buffer = io.BytesIO()
    final_pdf.save(output_buffer)
    output_buffer.seek(0)
    
    return send_file(output_buffer, as_attachment=True, download_name="Jaffray_Hearing_Bundle.pdf")

if __name__ == '__main__':
    # Config for Render.com (uses Environment Port)
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)