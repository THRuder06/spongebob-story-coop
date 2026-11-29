#pragma once
#include <stdint.h>
// Only expose the already established Actor owner during its own native creation.
// No substitute controller, ownership migration or lifecycle replay is permitted.
inline bool may_bind_owner(uintptr_t creating,uintptr_t actor_owner,uintptr_t pc_owner,
    bool pine_type,bool same_class,bool same_thread,unsigned callbacks,unsigned initializers){
    return creating&&actor_owner==creating&&!pc_owner&&pine_type&&same_class&&same_thread
        &&callbacks==1&&initializers==0;
}
