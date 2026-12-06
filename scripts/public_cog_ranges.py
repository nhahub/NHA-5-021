"""Read public COG windows through verified, bounded HTTP range requests."""
from functools import lru_cache
import io
import re

import requests


class RangeFile(io.RawIOBase):
    block = 512 * 1024

    def __init__(self,url):
        self.url=url
        self.pos=0
        self.http=requests.Session()
        r=self.http.get(url,headers={"Range":"bytes=0-0","Accept-Encoding":"identity"},timeout=40,stream=True)
        with r:
            r.raise_for_status()
            match=re.fullmatch(r"bytes 0-0/(\d+)",r.headers.get("Content-Range",""))
            if not match:raise OSError("Server did not honor file-size probe")
            self.size=int(match[1])
        self.cached=lru_cache(maxsize=32)(self.fetch)

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self,offset,whence=0):
        self.pos=offset if whence==0 else (self.pos+offset if whence==1 else self.size+offset)
        if self.pos<0:raise ValueError("Negative file offset")
        return self.pos

    def fetch(self,n):
        lo=n*self.block;hi=min(self.size,lo+self.block)-1
        for attempt in range(4):
            try:
                with self.http.get(self.url,headers={"Range":f"bytes={lo}-{hi}","Accept-Encoding":"identity"},timeout=50) as r:
                    r.raise_for_status()
                    if r.headers.get("Content-Range")!=f"bytes {lo}-{hi}/{self.size}" or len(r.content)!=hi-lo+1:
                        raise OSError("Truncated window range")
                    return r.content
            except (OSError,requests.RequestException):
                if attempt==3:raise

    def read(self,n=-1):
        end=self.size if n<0 else min(self.pos+n,self.size)
        parts=[]
        while self.pos<end:
            block=self.cached(self.pos//self.block)
            ix=self.pos%self.block
            piece=block[ix:ix+end-self.pos]
            if not piece:raise OSError("Premature end of range")
            parts.append(piece);self.pos+=len(piece)
        return b"".join(parts)

    def close(self):
        self.cached.cache_clear()
        self.http.close()
        super().close()
from rasterio.abc import FileContainer


class SingleRaster(FileContainer):
    def __init__(self,url):
        self.url=url

    def isfile(self,path):
        return str(path).replace("\\","/").split("/")[-1]=="window.tif"

    def isdir(self,path):
        return False

    def ls(self,path):
        return []

    def mtime(self,path):
        return 0

    def size(self,path):
        if not self.isfile(path):
            return 0
        with RangeFile(self.url) as f:
            return f.size

    def open(self,path,mode="rb"):
        if not self.isfile(path):
            raise FileNotFoundError(path)
        return RangeFile(self.url)

    def rm(self,path):
        raise PermissionError("Read-only raster")
