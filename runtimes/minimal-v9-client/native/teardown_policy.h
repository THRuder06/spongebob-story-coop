// Pure policy used by the real delegate wrapper. Tests never invoke Steam.
#pragma once
#include "admission.h"
namespace m2b {
inline bool delegate_allowed(bool deferred,Phase phase) {
    return !deferred || phase==Phase::World || phase==Phase::Connected;
}
inline bool metadata_allowed(bool listening,bool present,uint64_t lobby,uint64_t member,uint64_t expected) {
    return listening && present && lobby==expected && member==expected;
}
}
