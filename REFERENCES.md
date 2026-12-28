# Reference review

The following public implementations informed design choices. DocuMind uses original code. These repositories use different PDFs and do not provide a shared evaluation set for comparing accuracy.

| Implementation inspected | Design question | DocuMind decision |
|---|---|---|
| [Jai-kp](https://github.com/Jai-kp/PDF-RAG-chatbot/blob/acea277b48d4c63f9a196500ad32400165b6826c/app.py) | How should chunk overlap and conversation state work? | Split each page independently and keep a visible session transcript. |
| [subratlabs](https://github.com/subratlabs/ai-pdf-assistant/blob/98ac776e2b8afb1c4f81a532d9fa6d67d6c3ee03/app.py) | How can users verify citations? | Retain one-based PDF positions and expose the actual passages. |
| [dksrinath](https://github.com/dksrinath/pdf-chatbot-rag) | How should processing and retrieval be separated? | Keep the Streamlit interface separate from extraction and search. Page-level metadata is sufficient here. |
| [avanshh99](https://github.com/avanshh99/chatpdf/blob/a905577dc5409ebece630415d300f562e9b83ab0/app.py) | Does the index need to persist on disk? | Use an in-memory FAISS index per session and avoid loading serialized user indexes. |
| [patricnilackshan](https://github.com/patricnilackshan/Multi-PDF-Chat/blob/1684afd4906d3491f86a0f381d0a308e2a9e8ce3/app.py) | How much text should be retrieved? | Use short overlapping chunks and a top-four limit. |
| [aniketpotabatti](https://github.com/aniketpotabatti/Gemini-PDF-Question-Answering-System/blob/0509f10ca7975bb71b66cd39c45f0957517cda3d/app.py) | Which steps need a remote API? | Embed locally and invoke Gemini only when enabled. |
| [NarasimhaBR](https://github.com/NarasimhaBR/PDF-Chatbot-RAG/blob/d292810e9506a3bd62389a05af3a5d20bbecb0d6/app.py) | How should session resources be initialized? | Share only the pretrained encoder and keep the collection and questions in the current session. |

## Dependencies and sample data

- [MiniLM model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) and [Xenova ONNX conversion](https://huggingface.co/Xenova/all-MiniLM-L6-v2/tree/751bff37182d3f1213fa05d7196b954e230abad9). The CPU runtime and tokenizer are inference dependencies. No model training is involved.
- [FAISS similarity metrics](https://github.com/facebookresearch/faiss/wiki/MetricType-and-distances), [LangChain text splitters](https://docs.langchain.com/oss/python/integrations/splitters), [pypdf](https://pypdf.readthedocs.io/) and [Streamlit](https://docs.streamlit.io/).
- [Gemini REST API](https://ai.google.dev/api/generate-content) and [model catalog](https://ai.google.dev/gemini-api/docs/models).
- All three sample policies and question sets are fictional examples written for this project. They do not describe a real retailer.
