
import streamlit as st
import tempfile
import os
import io
import zipfile
import fitz
import pytesseract

from PIL import Image
from markitdown import MarkItDown

st.set_page_config(
    page_title="My MarkItDown",
    page_icon="📄",
    layout="wide"
)

st.title("📄 Document to Markdown Converter")
st.caption("Microsoft MarkItDown + English OCR")
st.divider()

uploaded_files = st.file_uploader(
    "Upload documents",
    type=[
        "pdf", "docx", "pptx", "xlsx",
        "xls", "csv", "html", "txt",
        "json", "xml", "jpg", "jpeg", "png"
    ],
    accept_multiple_files=True
)


def convert_pdf_ocr(file_path):
    doc = fitz.open(file_path)
    pages = []

    for page_number, page in enumerate(doc, start=1):
        text = page.get_text().strip()

        if not text:
            pix = page.get_pixmap(
                matrix=fitz.Matrix(2, 2),
                alpha=False
            )
            image = Image.open(
                io.BytesIO(pix.tobytes("png"))
            )
            text = pytesseract.image_to_string(
                image, lang="eng"
            ).strip()

        pages.append(
            f"## Page {page_number}\n\n{text}"
        )

    doc.close()
    return "\n\n".join(pages)


if "results" not in st.session_state:
    st.session_state.results = {}


if uploaded_files:

    st.info(f"{len(uploaded_files)} document(s) selected.")

    if st.button("Convert All Documents", type="primary"):

        st.session_state.results = {}
        converter = MarkItDown()

        progress = st.progress(0)

        for index, uploaded in enumerate(uploaded_files):

            temp_path = None

            try:
                suffix = os.path.splitext(uploaded.name)[1].lower()

                with tempfile.NamedTemporaryFile(
                    delete=False, suffix=suffix
                ) as temp:
                    temp.write(uploaded.getvalue())
                    temp_path = temp.name

                with st.spinner(f"Converting {uploaded.name}..."):

                    if suffix == ".pdf":

                        markdown = convert_pdf_ocr(temp_path)

                        if not markdown.strip():
                            raise ValueError(
                                "No text could be extracted."
                            )

                    else:
                        result = converter.convert(temp_path)
                        markdown = result.text_content

                    output_name = (
                        os.path.splitext(
                            os.path.basename(uploaded.name)
                        )[0] + ".md"
                    )

                    st.session_state.results[
                        f"{index}_{output_name}"
                    ] = {
                        "name": output_name,
                        "content": markdown
                    }

            except Exception as e:
                st.error(
                    f"Failed: {uploaded.name} - {e}"
                )

            finally:
                if temp_path and os.path.exists(temp_path):
                    os.remove(temp_path)

            progress.progress(
                (index + 1) / len(uploaded_files)
            )

        st.success(
            f"Converted {len(st.session_state.results)} "
            "document(s) successfully."
        )


if st.session_state.results:

    st.divider()
    st.subheader("Conversion Results")

    zip_buffer = io.BytesIO()

    with zipfile.ZipFile(
        zip_buffer, "w", zipfile.ZIP_DEFLATED
    ) as zip_file:

        for key, item in st.session_state.results.items():
            zip_file.writestr(
                item["name"],
                item["content"]
            )

    st.download_button(
        "📦 Download All as ZIP",
        data=zip_buffer.getvalue(),
        file_name="converted_markdown.zip",
        mime="application/zip",
        type="primary"
    )

    for key, item in st.session_state.results.items():

        with st.expander(f"📄 {item['name']}"):

            st.markdown(item["content"])

            st.download_button(
                "Download Markdown",
                data=item["content"],
                file_name=item["name"],
                mime="text/markdown",
                key=f"download_{key}"
            )
