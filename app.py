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


# ============================================
# TOKEN ESTIMATION UTILITY
# ============================================
def estimate_tokens(text):
    """
    Approximate token count.
    Rule of thumb: 1 token ~ 4 characters (English) or ~ 0.75 words.
    Accepts either a string or an integer character count.
    """
    if isinstance(text, int):
        char_count = text
    elif isinstance(text, float):
        char_count = int(text)
    else:
        if not text:
            return 0
        char_count = len(text)
    return max(1, char_count // 4)


def format_token_count(tokens):
    """Format token count with commas for readability."""
    return f"{tokens:,}"


# ============================================
# PDF OCR CONVERSION
# ============================================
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


# ============================================
# FILE TOKEN ESTIMATION
# ============================================
def estimate_file_tokens(uploaded_file):
    """
    Estimate tokens from an uploaded file.
    - Text-based files: read content directly.
    - Binary files (PDF, DOCX, etc.): estimate from file size
      (binary formats have overhead, text is ~40% of file size).
    """
    file_bytes = uploaded_file.getvalue()
    file_size = len(file_bytes)
    suffix = os.path.splitext(uploaded_file.name)[1].lower()

    text_extensions = {".txt", ".csv", ".html", ".json", ".xml", ".md"}

    if suffix in text_extensions:
        try:
            text_content = file_bytes.decode("utf-8", errors="ignore")
            return estimate_tokens(text_content)
        except Exception:
            return estimate_tokens(int(file_size * 0.5))
    else:
        # Binary files: rough estimate that ~40% of file size is text content
        estimated_text_chars = int(file_size * 0.4)
        return estimate_tokens(estimated_text_chars)


# ============================================
# ANONYMIZATION FUNCTION
# ============================================
def anonymize_text(text, rules):
    """Replace all terms based on anonymization rules."""
    for original, replacement in rules.items():
        if original.strip():
            text = text.replace(original, replacement)
    return text


# ============================================
# SESSION STATE INIT
# ============================================
if "results" not in st.session_state:
    st.session_state.results = {}

if "anonymization_rules" not in st.session_state:
    st.session_state.anonymization_rules = {}

if "file_token_estimates" not in st.session_state:
    st.session_state.file_token_estimates = {}


# ============================================
# FILE UPLOAD
# ============================================
uploaded_files = st.file_uploader(
    "Upload documents",
    type=[
        "pdf", "docx", "pptx", "xlsx",
        "xls", "csv", "html", "txt",
        "json", "xml", "jpg", "jpeg", "png"
    ],
    accept_multiple_files=True
)


# ============================================
# SHOW TOKEN ESTIMATE ON UPLOAD
# ============================================
if uploaded_files:

    st.info(f"{len(uploaded_files)} document(s) selected.")

    # Show per-file token estimates
    with st.expander("📊 File Size & Token Estimates", expanded=True):
        total_estimated_tokens = 0
        for uploaded in uploaded_files:
            file_size_kb = len(uploaded.getvalue()) / 1024
            est_tokens = estimate_file_tokens(uploaded)
            total_estimated_tokens += est_tokens

            if file_size_kb >= 1024:
                size_display = f"{file_size_kb / 1024:.2f} MB"
            else:
                size_display = f"{file_size_kb:.1f} KB"

            st.text(
                f"  📎 {uploaded.name:<30} | Size: {size_display:<12} | "
                f"≈ {format_token_count(est_tokens)} tokens (est.)"
            )

        st.markdown(
            f"**Total estimated input tokens: ~{format_token_count(total_estimated_tokens)}**"
        )

    # Store estimates for later comparison
    st.session_state.file_token_estimates = {}
    for uploaded in uploaded_files:
        st.session_state.file_token_estimates[uploaded.name] = estimate_file_tokens(uploaded)


# ============================================
# CONVERT BUTTON
# ============================================
if uploaded_files:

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

                    # Calculate markdown tokens
                    md_tokens = estimate_tokens(markdown)

                    # Get original file token estimate
                    original_tokens = st.session_state.file_token_estimates.get(
                        uploaded.name, 0
                    )

                    st.session_state.results[
                        f"{index}_{output_name}"
                    ] = {
                        "name": output_name,
                        "original_name": uploaded.name,
                        "content": markdown,
                        "edited_content": markdown,
                        "original_tokens": original_tokens,
                        "md_tokens": md_tokens,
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
# RESULTS SECTION
# ============================================
if st.session_state.results:

    st.divider()
    st.subheader("Conversion Results")

    # ========================================
    # TOKEN SUMMARY TABLE
    # ========================================
    with st.expander("📊 Token Analysis", expanded=True):
        total_original = 0
        total_md = 0
        total_edited = 0

        for key, item in st.session_state.results.items():
            original_tk = item["original_tokens"]
            md_tk = item["md_tokens"]
            edited_tk = estimate_tokens(item["edited_content"])
            total_original += original_tk
            total_md += md_tk
            total_edited += edited_tk

            diff = original_tk - md_tk
            diff_sign = "+" if diff < 0 else ""

            st.text(
                f"  📎 {item['original_name']}\n"
                f"     Original file ≈ {format_token_count(original_tk)} tokens  →  "
                f"Markdown = {format_token_count(md_tk)} tokens  |  "
                f"Diff: {diff_sign}{format_token_count(diff)} tokens"
            )

        st.markdown("---")
        total_diff = total_original - total_md
        diff_sign = "+" if total_diff < 0 else ""
        pct = ((total_original - total_md) / total_original * 100) if total_original > 0 else 0

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Original (est.)", f"~{format_token_count(total_original)}")
        col2.metric("Markdown", f"{format_token_count(total_md)}")
        col3.metric("Difference", f"{diff_sign}{format_token_count(total_diff)}")
        col4.metric("Reduction", f"{pct:.1f}%")

        # Show current edited tokens (after anonymization may change size)
        if total_edited != total_md:
            st.caption(
                f"⚡ Current edited content: ~{format_token_count(total_edited)} tokens "
                f"(anonymization/editing changed size by {total_edited - total_md:+,} tokens)"
            )

    # ========================================
    # ANONYMIZATION PANEL
    # ========================================
    with st.expander("🔒 Anonymize Terms (Find & Replace)", expanded=False):
        st.markdown("Add terms to replace across **all** documents before downloading.")

        col1, col2, col3 = st.columns([3, 3, 1])

        with col1:
            new_term = st.text_input(
                "Original term",
                placeholder="e.g., Acme Corp",
                key="anon_new_term"
            )
        with col2:
            new_replacement = st.text_input(
                "Replace with",
                placeholder="e.g., [ORG_1]",
                key="anon_new_replacement"
            )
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

            # Show match counts
            st.markdown("**Match Preview:**")
            for term, replacement in st.session_state.anonymization_rules.items():
                total_matches = 0
                for key, item in st.session_state.results.items():
                    count = item["edited_content"].count(term)
                    total_matches += count
                st.text(
                    f"  '{term}' → '{replacement}' : {total_matches} occurrence(s)"
                )

            col_apply, col_clear = st.columns(2)
            with col_apply:
                if st.button(
                    "✅ Apply Anonymization to All",
                    type="primary",
                    use_container_width=True
                ):
                    for key, item in st.session_state.results.items():
                        item["edited_content"] = anonymize_text(
                            item["edited_content"],
                            st.session_state.anonymization_rules
                        )
                        # Force update the editor widget state
                        editor_key = f"editor_{key}"
                        st.session_state[editor_key] = item["edited_content"]
                    st.success(
                        "Anonymization applied! "
                        "Edit further in each document's editor below."
                    )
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
    # EDITABLE MARKDOWN PER DOCUMENT
    # ========================================
    for key, item in st.session_state.results.items():

        with st.expander(f"📄 {item['name']}", expanded=True):

            # Token info for this document
            current_tokens = estimate_tokens(item["edited_content"])
            st.caption(
                f"Original ≈ {format_token_count(item['original_tokens'])} tokens → "
                f"Markdown = {format_token_count(item['md_tokens'])} tokens → "
                f"Current = {format_token_count(current_tokens)} tokens"
            )

            # Tab for Edit vs Preview
            tab_edit, tab_preview = st.tabs(["✏️ Edit", "👁️ Preview"])

            with tab_edit:
                edited = st.text_area(
                    "Edit Markdown",
                    value=st.session_state.get(
                        f"editor_{key}", item["edited_content"]
                    ),
                    height=400,
                    key=f"editor_{key}",
                    label_visibility="collapsed"
                )
                # Update the edited content in session state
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
