
import streamlit as st
import tempfile
import os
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
    "Upload documents",
    type=[
        "pdf", "docx", "pptx", "xlsx",
        "xls", "csv", "html", "txt",
        "json", "xml", "jpg", "jpeg", "png"
    ],
    accept_multiple_files=True
)

if uploaded_files:
    if st.button("Convert Documents", type="primary"):

        converter = MarkItDown()

        for uploaded in uploaded_files:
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

                st.success(f"Converted: {uploaded.name}")

                with st.expander("Preview Markdown"):
                    st.markdown(markdown)

                st.download_button(
                    label=f"Download {uploaded.name}.md",
                    data=markdown,
                    file_name=uploaded.name + ".md",
                    mime="text/markdown",
                    key=uploaded.name
                )

            except Exception as e:
                st.error(f"Error converting {uploaded.name}: {e}")

            finally:
                if temp_path and os.path.exists(temp_path):
                    os.remove(temp_path)

