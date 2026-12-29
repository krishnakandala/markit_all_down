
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
st.caption("Microsoft MarkItDown + English OCR | Edit & Anonymize")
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


def anonymize_text(text, rules):
    """Replace all terms based on anonymization rules."""
    for original, replacement in rules.items():
        if original.strip():
            text = text.replace(original, replacement)
    return text


# Initialize session states
if "results" not in st.session_state:
    st.session_state.results = {}

if "anonymization_rules" not in st.session_state:
    st.session_state.anonymization_rules = {}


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
                        "content": markdown,
                        "edited_content": markdown  # editable copy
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


# ============================================
# RESULTS SECTION - Edit & Anonymize Features
# ============================================
if st.session_state.results:

    st.divider()
    st.subheader("Conversion Results")

    # ========================================
    # FEATURE 2: ANONYMIZATION PANEL
    # ========================================
    with st.expander("🔒 Anonymize Terms (Find & Replace)", expanded=False):
        st.markdown("Add terms to replace across **all** documents before downloading.")

        col1, col2, col3 = st.columns([3, 3, 1])

        with col1:
            new_term = st.text_input("Original term", placeholder="e.g., Acme Corp")
        with col2:
            new_replacement = st.text_input("Replace with", placeholder="e.g., [ORG_1]")
        with col3:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("➕ Add Rule", use_container_width=True):
                if new_term.strip():
                    st.session_state.anonymization_rules[new_term.strip()] = new_replacement.strip()
                    st.rerun()
                else:
                    st.warning("Enter a term to replace.")

        # Show existing rules
        if st.session_state.anonymization_rules:
            st.markdown("**Active Rules:**")
            rules_df = {
                "Original Term": list(st.session_state.anonymization_rules.keys()),
                "Replacement": list(st.session_state.anonymization_rules.values())
            }
            st.table(rules_df)

            # Show match counts across all documents
            st.markdown("**Match Preview:**")
            for term, replacement in st.session_state.anonymization_rules.items():
                total_matches = 0
                for key, item in st.session_state.results.items():
                    count = item["edited_content"].count(term)
                    total_matches += count
                st.text(f"  '{term}' → '{replacement}' : {total_matches} occurrence(s)")

            col_apply, col_clear = st.columns(2)
            with col_apply:
                if st.button("✅ Apply Anonymization to All", type="primary", use_container_width=True):
                    for key, item in st.session_state.results.items():
                        item["edited_content"] = anonymize_text(
                            item["edited_content"],
                            st.session_state.anonymization_rules
                        )
                    st.success("Anonymization applied to all documents!")
            with col_clear:
                if st.button("🗑️ Clear All Rules", use_container_width=True):
                    st.session_state.anonymization_rules = {}
                    st.rerun()

    # ========================================
    # DOWNLOAD ALL AS ZIP
    # ========================================
    zip_buffer = io.BytesIO()

    with zipfile.ZipFile(
        zip_buffer, "w", zipfile.ZIP_DEFLATED
    ) as zip_file:

        for key, item in st.session_state.results.items():
            zip_file.writestr(
                item["name"],
                item["edited_content"]
            )

    st.download_button(
        "📦 Download All as ZIP",
        data=zip_buffer.getvalue(),
        file_name="converted_markdown.zip",
        mime="application/zip",
        type="primary"
    )

    # ========================================
    # FEATURE 1: EDITABLE MARKDOWN PER DOCUMENT
    # ========================================
    for key, item in st.session_state.results.items():

        with st.expander(f"📄 {item['name']}", expanded=True):

            # Tab for Edit vs Preview
            tab_edit, tab_preview = st.tabs(["✏️ Edit", "👁️ Preview"])

            with tab_edit:
                edited = st.text_area(
                    "Edit Markdown",
                    value=item["edited_content"],
                    height=400,
                    key=f"editor_{key}",
                    label_visibility="collapsed"
                )
                # Update the edited content in session state
                if edited != item["edited_content"]:
                    st.session_state.results[key]["edited_content"] = edited

                st.download_button(
                    "💾 Download Edited Markdown",
                    data=edited,
                    file_name=item["name"],
                    mime="text/markdown",
                    key=f"download_{key}"
                )

            with tab_preview:
                st.markdown(item["edited_content"])
