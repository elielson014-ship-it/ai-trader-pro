"""Private, per-account VERA preferences and technical signal archive.

The Supabase service client is used only on the server after account approval.
Only settings and signal metadata are stored: never passwords, auth tokens,
API keys, or raw provider quote samples.
"""
from gzip import compress, decompress
import json
from threading import RLock
from uuid import UUID
import pandas as pd

BUCKET = "vera-account-state-v1"
LOCK = RLock()
PREF_KEYS = {"simple_market","monitor_period","monitor_auto_v41","monitor_sound",
             "chart_overlays","catalog_show","vera_portable_enabled","vera_navigation"}
PREF_PREFIXES = ("selection_","detail_","monitor_source_","extra_symbol_")
TIME_FIELDS = ("target","Registro UTC","Vela avaliada UTC","Leitura observada UTC","Aviso de abertura UTC","Rearme UTC")
TEXT_FIELDS = ("Fonte","Ativo","Leitura","Direção observada","Avaliação","Gatilho","Regra","Força","Tendência","Padrão de candle")
NUMBER_FIELDS = ("Minutos","Confluência","Confluências possíveis")
RESULTS = {"Pendente","Sem vela correspondente","Acerto","Erro","Empate"}
SOURCES = {"Kraken","Twelve Data","biquote"}


def pref_key(key):
    return isinstance(key,str) and (key in PREF_KEYS or key.startswith(PREF_PREFIXES))


def clean_preferences(prefs):
    cleaned={}
    for key,value in prefs.items():
        if not pref_key(key) or len(key)>120: continue
        if key.startswith("selection_"):
            if isinstance(value,list) and all(isinstance(v,str) and len(v)<=60 for v in value):
                cleaned[key]=value[:100]
        elif key in {"monitor_auto_v41","monitor_sound","chart_overlays","catalog_show","vera_portable_enabled"}:
            if type(value) is bool: cleaned[key]=value
        elif isinstance(value,str) and len(value)<=120:
            cleaned[key]=value
    return cleaned


def encode_record(record):
    data={k:str(record[k]) for k in TEXT_FIELDS if k in record}
    data.update({k:int(record[k]) for k in NUMBER_FIELDS if k in record})
    for k in TIME_FIELDS:
        if record.get(k) is not None:
            data[k]=pd.Timestamp(record[k]).isoformat()
    return data


def decode_record(raw):
    item={k:str(raw[k]) for k in TEXT_FIELDS if k in raw}
    item.update({k:int(raw[k]) for k in NUMBER_FIELDS if k in raw})
    for k in TIME_FIELDS:
        if raw.get(k) is not None:
            item[k]=pd.to_datetime(raw[k],utc=True)
    if (item["Fonte"] not in SOURCES or not 1<=item["Minutos"]<=1440 or not item["Ativo"]
        or len(item["Ativo"])>60 or item["Leitura"] not in ("CALL","PUT")
        or item["Avaliação"] not in RESULTS or pd.isna(item["target"]) or pd.isna(item["Registro UTC"])):
        raise ValueError("Registro de sinal inválido")
    target=item["target"]
    item["Vela avaliada UTC"]=target
    if item.get("Rearme UTC") is not None and (pd.isna(item["Rearme UTC"]) or item["Rearme UTC"]<target):
        item.pop("Rearme UTC",None)
    return (item["Fonte"],item["Ativo"],item["Minutos"],target),item


def pack(prefs,history):
    archive={"version":1,"preferences":clean_preferences(prefs),"history":[encode_record(r) for r in history.values()]}
    return compress(json.dumps(archive,ensure_ascii=False,separators=(",",":")).encode("utf-8"),mtime=0)


def unpack(blob):
    archive=json.loads(decompress(blob).decode("utf-8"))
    if archive.get("version")!=1 or not isinstance(archive.get("history"),list) or not isinstance(archive.get("preferences"),dict):
        raise ValueError("Arquivo de conta incompatível")
    history=dict(decode_record(record) for record in archive["history"])
    return clean_preferences(archive["preferences"]),history


def merge_history(saved, incoming):
    """Never delete stored records or downgrade a previously resolved outcome."""
    merged=dict(saved)
    for key,record in incoming.items():
        # Private quote samples remain in session only.
        _,new=decode_record(encode_record(record))
        previous=merged.get(key)
        if previous is None:
            merged[key]=new
            continue
        # The first registered direction is authoritative; avoid rewriting it.
        if previous["Leitura"]!=new["Leitura"]:
            continue
        result=dict(previous)
        for field in ("Leitura observada UTC","Aviso de abertura UTC","Rearme UTC"):
            if new.get(field) is not None and (result.get(field) is None or new[field]<result[field]):
                result[field]=new[field]
        if previous["Avaliação"] not in ("Acerto","Erro","Empate"):
            if new["Avaliação"] in ("Acerto","Erro","Empate") or (previous["Avaliação"]=="Pendente" and new["Avaliação"]=="Sem vela correspondente"):
                result["Avaliação"]=new["Avaliação"]
                result["Direção observada"]=new.get("Direção observada","—")
        for field in ("Gatilho","Confluências possíveis","Regra","Força","Tendência","Padrão de candle"):
            if field in new and field not in result: result[field]=new[field]
        merged[key]=result
    return merged


def missing(error, kind):
    text=(str(error)+" "+str(getattr(error,"message",""))+" "+str(getattr(error,"error",""))).lower()
    if kind=="object":
        return any(x in text for x in ("object not found","nosuchkey","no such key","object_not_found"))
    return any(x in text for x in ("bucket not found","nosuchbucket","no such bucket","bucket_not_found"))


class AccountStore:
    def __init__(self,storage,account_id):
        self.storage=storage
        self.path=str(UUID(str(account_id)))+"/state.json.gz"
        self.ready=False

    def _files(self):
        if not self.ready:
            try:
                bucket=self.storage.get_bucket(BUCKET)
            except Exception as exc:
                if not missing(exc,"bucket"): raise
                try:
                    self.storage.create_bucket(BUCKET,options={"public":False,"allowed_mime_types":["application/gzip"]})
                except Exception:
                    # Another session may have created it concurrently.
                    pass
                bucket=self.storage.get_bucket(BUCKET)
            public=bucket.get("public") if isinstance(bucket,dict) else getattr(bucket,"public",None)
            if public is not False:
                raise RuntimeError("O armazenamento de preferências não está privado.")
            self.ready=True
        return self.storage.from_(BUCKET)

    def _read(self):
        try:
            blob=self._files().download(self.path)
        except Exception as exc:
            if not missing(exc,"object"): raise
            return {},{}
        return unpack(blob)

    def load(self):
        with LOCK:
            return self._read()

    def save(self,preference_patch,history_patch):
        # Read/merge/write under one worker lock, avoiding lost writes from
        # simultaneous tabs of the same account on this Streamlit instance.
        with LOCK:
            saved_prefs,saved_history=self._read()
            updated=dict(saved_prefs)
            updated.update(clean_preferences(preference_patch))
            history=merge_history(saved_history,history_patch)
            if updated!=saved_prefs or history!=saved_history:
                self._files().upload(path=self.path,file=pack(updated,history),
                    file_options={"content-type":"application/gzip","cache-control":"0","upsert":"true"})
            return updated,history
