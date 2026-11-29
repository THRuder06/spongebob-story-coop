#pragma once
#include <stdint.h>
#include <stddef.h>
namespace m2b {
// Synchronous same-process Lua snapshot. Zero is meaningful (no connection).
// seq, connection, local_players, steam, authority, campaign, pc_owned,
// pawn_owned, camera_owned, controller_role, pawn_role, connection_pc_owned.
inline bool world_fields(const char* text,size_t n,uint64_t (&fields)[12]) {
    size_t p=0;
    for(unsigned i=0;i<12;++i){
        if(p==n||text[p]<'0'||text[p]>'9')return false;
        const size_t start=p;uint64_t v=0;
        while(p<n&&text[p]>='0'&&text[p]<='9'){
            unsigned d=unsigned(text[p++]-'0');
            if(v>(uint64_t(INT64_MAX)-d)/10)return false;
            v=v*10+d;
        }
        if(p-start>1&&text[start]=='0')return false;
        fields[i]=v;
        if(i<11 && (p==n||text[p++]!=' '))return false;
    }
    if(p<n&&text[p]=='\r')++p;
    if(p<n&&text[p]=='\n')++p;
    if(p!=n||!fields[0]||fields[2]>8||fields[9]>3||fields[10]>3)return false;
    for(unsigned i=3;i<=8;++i)if(fields[i]>1)return false;
    return fields[11]<=1;
}
}
