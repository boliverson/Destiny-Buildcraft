"""Retain only definitions referenced by a private capture, stream the public Manifest."""
import codecs
import json

MAX_ENTRY = 16 * 1024 * 1024


def referenced_hashes(snapshot):
    found=set()
    work=[snapshot]
    while work:
        node=work.pop()
        if isinstance(node,list):
            work.extend(node)
        elif isinstance(node,dict):
            for key,value in node.items():
                if key in ("itemHash","plugHash","plugItemHash") and type(value) is int and 0<value<2**32:
                    found.add(str(value))
                if isinstance(value,(dict,list)):
                    work.append(value)
    if not found or len(found)>50_000:
        raise ValueError("Invalid inventory definition references.")
    return found


def selected_items(source, snapshot, *, limit=250*1024*1024, chunk_size=65536):
    """Read one JSON object without materializing the entire definition table."""
    remaining=limit
    stream=codecs.getincrementaldecoder("utf-8")()
    decoder=json.JSONDecoder()
    keep=referenced_hashes(snapshot)
    result={}
    buffer=""
    pos=0
    eof=False

    def more():
        nonlocal buffer,pos,eof,remaining
        if eof:
            return False
        raw=source.read(min(chunk_size,remaining+1))
        remaining-=len(raw)
        if remaining<0:
            raise ValueError("Public Manifest exceeds the size limit.")
        eof=not raw
        buffer=buffer[pos:]+stream.decode(raw,final=eof)
        pos=0
        if len(buffer)>MAX_ENTRY:
            raise ValueError("A public Manifest member exceeds the size limit.")
        return bool(raw) or bool(buffer)

    def nonspace():
        nonlocal pos
        while True:
            while pos<len(buffer) and buffer[pos] in " \t\r\n":
                pos+=1
            if pos<len(buffer):
                return buffer[pos]
            if eof:
                return ""
            more()

    def expect(marker):
        nonlocal pos
        if nonspace()!=marker:
            raise ValueError("Invalid public Manifest JSON object.")
        pos+=1

    def value():
        nonlocal pos
        nonspace()
        while True:
            try:
                obj,end=decoder.raw_decode(buffer,pos)
                pos=end
                return obj
            except json.JSONDecodeError:
                if eof:
                    raise ValueError("Truncated public Manifest JSON.") from None
                more()

    expect("{")
    if nonspace()!="}":
        while True:
            if nonspace()!='"':
                raise ValueError("Invalid Manifest key.")
            key=value()
            expect(":")
            if nonspace()!="{":
                raise ValueError("Invalid Manifest definition.")
            item=value()
            if key in keep:
                result[key]=item
            if nonspace()=="}":
                break
            expect(",")
    expect("}")
    if nonspace():
        raise ValueError("Unexpected data after the public Manifest.")
    return result
