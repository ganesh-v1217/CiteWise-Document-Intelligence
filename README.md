# DocuMind | Gemini document Q&A with local evidence fallback

Ask questions across searchable PDFs. DocuMind retrieves passages locally, then automatically sends each supported question to Gemini for a cited answer when a key is configured. If generation times out, hits a quota limit or lacks valid citations, the app shows a labelled local excerpt and preserves the chat.

## Start in your existing Jupyter environment

1. Extract the entire ZIP into a new folder. No previous project files are needed.
2. Open **Start_Here.ipynb** inside DocuMind_RAG in Jupyter. Choose **Python (DocuMind)** and run the one code cell with Shift+Enter.
3. Use the new browser tab or click the printed address. The launcher starts at port 8521 and skips occupied ports, so an older app on 8501 can stay open.
4. Enter your existing key in **Gemini API key** in the sidebar and press Enter, or use a private .env file. Leave **Use Gemini automatically** on.
5. Choose **Explore sample PDFs**. Ask the questions below one at a time. Look for **Gemini answer** above each generated reply. A **Local fallback** label means you are reading extracted evidence instead.

| Question | Expected evidence |
|---|---|
| How much does express shipping cost? | 140 rupees, Orders.pdf page 2 |
| How long does a card refund take after inspection? | Seven business days, Returns.pdf page 3 |
| When do unused reward points expire? | 12 months, Rewards.pdf page 4 |

Expand a source to read the page passage. Open **Documents & summaries** and click **Summarize document** for a Gemini summary. Try a two-part question such as “What is the minimum purchase for free shipping and how many reward points can I redeem at minimum?”

To use your own documents, select searchable PDFs in the sidebar and click **Index PDFs**. A successful replacement resets the chat. Invalid input keeps the previous collection. Sessions are temporary. Include enough detail in each question because the transcript is displayed locally and is not used as model context.

## Automatic generation and privacy

With a key configured, each question with matching evidence and each summary request can make one billable API call. The question and selected passages go to Google. Switch off **Use Gemini automatically** before asking about sensitive documents. No matches means no Gemini request. With no key the app shows local excerpts. A fallback does not disable Gemini for the next question. A sidebar key takes priority over a saved key. Never paste your key into notebook cells, screenshots or GitHub.

To reuse a key across restarts, you may create a private .env from .env.example. The default model is gemini-3.1-flash-lite. The launcher reads only this project's .env or an existing GEMINI_API_KEY environment variable. Restart after editing .env. Local-only use needs neither file.

The Gemini worker uses the REST API and runs in a separate process with a 22-second wait limit. The UI keeps the evidence when generation fails. No retry runs automatically. Citation checks reject generated lines without an in-range source ID. A valid number alone does not guarantee factual support. Always check the cited text.

## Alternative startup

Double-click Run_DocuMind.bat on Windows. It looks for the existing documind Anaconda environment or a project .venv. On a fresh machine, use 64-bit Python 3.12 and internet access for package installation. From the extracted folder in PowerShell run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe launch.py
```

If packages are missing in the notebook kernel, run `%pip install -r requirements.txt` once in that kernel, then restart it. Local search requires Streamlit and PyPDF. If the encoder is unavailable it uses keyword search. If FAISS is unavailable it can search normalized embeddings with NumPy. The UI names the active method. Setup was tested on Linux with Python 3.12. The Windows launcher has not been executed on Windows.

## Implementation

- **search.py** preserves the filename and one-based PDF position. LangChain splits within pages at 650 characters with up to 100 characters of overlap. A basic character splitter is available if the library fails to load.
- The included Apache-2.0 [MiniLM model](models/NOTICE.md) creates normalized 384-dimensional vectors locally. FAISS inner products yield cosine similarity. Search returns up to four passages above a 0.32 similarity threshold per query. That heuristic can miss evidence or retrieve irrelevant material.
- For common two-part questions the app runs two searches and places up to four passages in the final evidence list. Weighted word overlap selects a short sentence. **Local excerpts are extracted text.** The app attempts generation automatically when enabled with a key and relevant evidence.
- **generation.py** sends numbered passages to Gemini and validates citation IDs. **app.py** manages chat history, keys and the active collection in Streamlit session state. Only the encoder is cached between sessions.
- Local highlights select a sentence from up to six evenly spaced pages. Generated summaries use only those excerpts and may omit important points. PDF extraction can lose tables and layout. Scanned pages need OCR outside the app. Use trusted English-language PDFs, up to six files, 30 MB combined, 250 pages and 1,800 passages.
- Sample documents are fictional. The searchable model files are included so the first run can work offline once dependencies are installed. For attribution see [references](REFERENCES.md).

## Results from this build

| Check | Result |
|---|---|
| First result from the expected file and page | 24 / 24 sample questions |
| Local excerpt contains the expected literal phrase | 22 / 24 |
| Both expected pages in the evidence list | 8 / 8 paired questions |
| Expected page among top four passages on three research papers | 16 / 18 |
| Unit tests | 11 passed |
| Streamlit test | Automatic generation, simulated timeout, quota limit and recovery, summaries, upload and reset passed |

The saved sample run used MiniLM and FAISS. These figures measure retrieval and phrase matching on small hand-labelled sets. Missing phrases occurred on the address-edit window and the missing-parcel investigation period. Read the full source to check the answer. No live Gemini generation accuracy is claimed. The third-party research test uses 50 PDF pages and 336 chunks. Its questions reference [Attention Is All You Need](https://arxiv.org/abs/1706.03762), [BERT](https://arxiv.org/abs/1810.04805) and [RAG](https://arxiv.org/abs/2005.11401). The source PDFs are downloaded only with the optional papers flag and excluded from this ZIP.

Run these commands from an activated environment to reproduce checks.

```bash
python -m unittest discover -s tests -v
python smoke_test.py
python evaluate.py
python evaluate.py --papers
```

The first three checks work without a Gemini key. The papers flag needs internet on first use. Evaluation replaces [sample results](results/sample.json) and, when requested, [paper results](results/papers.json). The UI test uses a simulated remote response and does not submit your key.

## GitHub

Keep the folder structure and include models/LICENSE.txt and models/NOTICE.md with the weights. Never commit .env, real documents, .papers, virtual environments or private notebook outputs. The example environment file contains no secret.
