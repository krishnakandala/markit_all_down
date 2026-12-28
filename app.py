
import streamlit as st
import tempfile
import os
import io
import zipfile
from markitdown import MarkItDown

st.set_page_config(
    page_title="My MarkItDown",
    page_icon="📄",
    layout="wide"
)

st.title("📄 Document to Markdown Converter")
st.caption("Powered by Microsoft MarkItDown")
st.divider()

uploaded_files = st.file_uploader(
    "Upload multiple documents",
    type=[
        "pdf", "docx", "pptx", "xlsx",
        "xls", "csv", "html", "txt",
        "json", "xml", "jpg", "jpeg", "png"
    ],
    accept_multiple_files=True
)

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
                suffix = os.path.splitext(uploaded.name)[1]

                with tempfile.NamedTemporaryFile(
                    delete=False, suffix=suffix
                ) as temp:
                    temp.write(uploaded.getvalue())
                    temp_path = temp.name

                with st.spinner(f"Converting {uploaded.name}..."):
                    result = converter.convert(temp_path)
                    markdown = result.text_content

                output_name = os.path.splitext(
                    os.path.basename(uploaded.name)
                )[0] + ".md"

                st.session_state.results[
                    f"{index}_{output_name}"
                ] = {
                    "name": output_name,
                    "content": markdown
                }

            except Exception as e:
                st.error(f"Failed: {uploaded.name} - {e}")

            finally:
                if temp_path and os.path.exists(temp_path):
                    os.remove(temp_path)

            progress.progress((index + 1) / len(uploaded_files))

        st.success(
            f"Conversion completed: "
            f"{len(st.session_state.results)} document(s)."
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

    st.divider()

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
