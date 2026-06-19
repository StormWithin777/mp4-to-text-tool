import fitz  # PyMuPDF

# Open the PDF file
doc = fitz.open('agent-西安交通大学-刘岳彬.pdf')

# Extract text from all pages
text = ""
for page in doc:
    text += page.get_text()

# Save to a text file
with open('resume_content.txt', 'w', encoding='utf-8') as f:
    f.write(text)

print("PDF content extracted to resume_content.txt")
