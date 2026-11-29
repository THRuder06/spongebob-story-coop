#pragma once
#include <stdint.h>
#include <stddef.h>
namespace m2b {
// Five canonical positive decimal integers. No signs, overflow or extra fields.
inline bool request_fields(const char* text,size_t n,uint64_t (&fields)[5]) {
    size_t p=0;
    for(unsigned i=0;i<5;++i){
        if(p==n||text[p]<'1'||text[p]>'9')return false;
        uint64_t v=0;
        while(p<n&&text[p]>='0'&&text[p]<='9'){
            unsigned digit=unsigned(text[p++]-'0');
            if(v>(uint64_t(INT64_MAX)-digit)/10)return false;
            v=v*10+digit;
        }
        fields[i]=v;
        if(i<4){if(p==n||text[p++]!=' ')return false;}
    }
    if(p<n&&text[p]=='\r')++p;
    if(p<n&&text[p]=='\n')++p;
    return p==n&&fields[1]<=UINT32_MAX;
}
}
