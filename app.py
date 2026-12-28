"""DocuMind • Gemini PDF question answering with local fallback."""
import os
import time
import streamlit as st
from search import ROOT, Collection, get_encoder, samples, UNKNOWN
from generation import enhance

st.set_page_config(page_title='DocuMind | Reading room',page_icon='📖',layout='wide')
st.markdown("""<style>
.block-container{max-width:1030px;padding-top:3.8rem;padding-bottom:5rem}
h1{letter-spacing:-1.6px} .eyebrow{font-size:.76rem;color:#087466;font-weight:700;letter-spacing:2px}
[data-testid="stMetricValue"]{font-size:1.55rem}
[data-testid="stSidebar"] h2{letter-spacing:-1px}
.stButton button{border-radius:10px}
</style>""",unsafe_allow_html=True)

@st.cache_resource
def encoder():
    return get_encoder()

s=st.session_state
for k,v in dict(library=None,history=[],revision=0,sample=False).items():
    s.setdefault(k,v)

def replace(files,demo=False):
    try:
        with st.spinner('Reading pages and building a local index…'):
            candidate=Collection(files,encoder())
    except ValueError as err:
        st.warning(str(err))
        return
    except Exception:
        st.warning('Could not read this collection. Try a smaller, searchable PDF. Existing documents are unchanged.')
        return
    s.library=candidate
    s.history=[]
    s.revision+=1
    s.sample=demo
    st.rerun()

try:
    from dotenv import dotenv_values
    settings=dotenv_values(ROOT/'.env')
except Exception:
    settings={}
default_key=(settings.get('GEMINI_API_KEY') or os.getenv('GEMINI_API_KEY','')).strip()
model=settings.get('GEMINI_MODEL') or 'gemini-3.1-flash-lite'

with st.sidebar:
    st.markdown('## ◩  DocuMind')
    st.caption('YOUR COLLECTION')
    files=st.file_uploader('Choose searchable PDFs',type=['pdf'],accept_multiple_files=True,key=f'files{s.revision}')
    st.caption('6 files · 30 MB combined · 250 pages')
    if st.button('Index PDFs',type='primary',width='stretch',disabled=not files):
        replace([(f.name,f.getvalue()) for f in files])
    if st.button('Load sample collection',width='stretch'):
        replace(samples(),True)
    st.caption('A new collection replaces the current chat.')
    st.divider()
    st.caption('ANSWER MODE')
    enabled=st.toggle('Use Gemini automatically',value=True,key='use_gemini')
    entered=st.text_input('Gemini API key',type='password',disabled=not enabled,key='session_key',
                              placeholder='Saved key available' if default_key else 'Paste key and press Enter')
    if enabled:
        st.caption('Each question or summary sends selected PDF passages and the request to Google. API charges may apply. Switch off for private PDFs.')
        key=entered.strip() or default_key
        if key:
            st.caption('Gemini ready to try · '+model)
        else:
            st.caption('No key set. Showing local excerpts until you add a key.')
    else:
        key=''
        st.caption('Local only. No Gemini requests.')
    st.divider()
    if st.button('Clear chat',width='stretch',disabled=not s.history):
        s.history=[]
        st.rerun()
    if st.button('Remove documents',width='stretch',disabled=s.library is None):
        s.library=None
        s.revision+=1
        s.sample=False
        s.history=[]
        st.rerun()

lib=s.library
mode='GEMINI + SOURCES' if key else 'LOCAL EXCERPTS'
st.markdown(f'<div class="eyebrow">READING ROOM &nbsp; / &nbsp; {mode}</div>',unsafe_allow_html=True)
if key:
    st.caption('Gemini receives your question and retrieved passages. Switch it off in the sidebar for local-only search.')
elif enabled:
    st.info('Enter a Gemini API key in the sidebar to generate cited answers automatically. Local excerpts are available now.')
st.title('Ask your documents')
if lib is None or s.sample:
    st.info('**Upload your own PDFs**  \nClick the arrow at the top left to open the sidebar. Under **Choose searchable PDFs**, select your files, then click **Index PDFs**.')
if lib is None:
    st.write('Ask across PDFs, compare answers and check the original pages.')
    with st.container(border=True):
        st.subheader('Explore a sample collection')
        st.caption('Three fictional store guides  ·  12 searchable pages')
        for col,title,description in zip(st.columns(3),['Orders','Returns','Rewards'],
                ['Delivery fees and delays','Refunds and damaged goods','Points and membership']):
            col.markdown('**'+title+'**')
            col.caption(description)
        if st.button('Explore sample PDFs →',type='primary'):
            replace(samples(),True)
    st.stop()

names=list(dict.fromkeys(p.file for p in lib.pages))
for col,title,value in zip(st.columns(4),['Documents','Pages','Words','Passages'],
        [len(names),len(lib.pages),sum(len(p.text.split()) for p in lib.pages),len(lib.chunks)]):
    col.metric(title,f'{value:,}')
st.caption(lib.mode+'   ·   Expand a numbered source to check the supporting text.')
if lib.skipped:
    st.info(f'Skipped {len(lib.skipped)} unreadable or blank pages. Scans need OCR.')
with st.expander('Documents & summaries'):
    name=st.selectbox('Document',names,key=f'summary{s.revision}')
    st.caption('Summaries use excerpts from up to six pages spread across the document and may omit details.')
    summarize=st.button('Summarize document' if key else 'Show key sentences')
    for doc in names:
        st.text(f'{doc}  ·  {sum(p.file==doc for p in lib.pages)} readable pages')
    if lib.skipped:
        st.text('Skipped pages: '+', '.join(f'{f} p. {n}' for f,n in lib.skipped))

notes={'insufficient':'Gemini found insufficient evidence. Verify the related excerpt before using it.',
       'slow':'Gemini took too long. Showing the retrieved passage. Your next question will try Gemini again.',
       'quota':'Gemini’s usage limit was reached. Showing source text. The next question will try Gemini again.',
       'access':'Gemini could not verify access. Check the key in the sidebar when convenient.',
       'model':'That Gemini model is unavailable for this account. Local search is active.',
       'citation':'Gemini did not provide usable citations. Showing only the original evidence.',
       'offline':'Gemini is unavailable. You can continue asking questions locally.'}

def show(item):
    with st.chat_message('user'):
        st.text(item['question'])
    with st.chat_message('assistant'):
        st.caption(item['label']+f"  ·  {item['ms']/1000:.2f} s")
        st.text(item['text'])
        if item.get('note'):
            st.caption(item['note'])
        for j,p in enumerate(item['parts'],1):
            with st.expander(f'[{j}] {p.file} · Page {p.page}'):
                st.text(p.text)

choice=None
if s.sample and not s.history:
    st.markdown('**Try a question**')
    for col,q in zip(st.columns(3),['How much does express shipping cost?','How long does a card refund take?','When do points expire?']):
        if col.button(q,width='stretch'):
            choice=q
for item in s.history:
    show(item)
typed=st.chat_input('Ask a complete question about your PDFs',max_chars=1200)
q=('Summarize these highlights from '+name) if summarize else (typed or choice)
if q and q.strip():
    started=time.perf_counter()
    try:
        text,parts=lib.highlights(name) if summarize else lib.ask(q)
    except Exception:
        st.warning('Unable to search this collection. Try re-indexing the document. Your previous answers are still here.')
        st.stop()
    item=dict(question=q,text=text,parts=parts,note='',summary=summarize,
              label='Local highlights' if summarize else 'Local excerpt' if parts else 'No matching evidence',
              ms=1000*(time.perf_counter()-started))
    # Commit the local turn first. Replaying history never makes another API call.
    s.history.append(item)
    if key and parts:
        item['label']='Local fallback · highlights' if summarize else 'Local fallback · excerpt'
        item['note']='Generation interrupted. Your local evidence is still available.'
        with st.chat_message('user'):
            st.text(q)
        with st.spinner('Gemini is reading the selected passages…'):
            try:
                generated,status=enhance(q,parts,key,model)
            except Exception:
                generated,status=None,'offline'
        if generated:
            item.update(text=generated,label='Gemini summary' if summarize else 'Gemini answer',note='')
        else:
            item['note']=notes.get(status,notes['offline'])
    item['ms']=1000*(time.perf_counter()-started)
    st.rerun()
