-- One best-effort native cleanup, only on the existing installed owner thread.
-- Never proves restoration: the supervisor must read actual native events.
return function(owner_gate, camera_tick)
    local attempted=false
    return function()
        if attempted then return 'already_attempted' end
        attempted=true -- failures/refusals cannot be retried
        local admitted, value=pcall(owner_gate,true)
        if not admitted then return 'gate_error',tostring(value) end
        if value~=true then return 'gate_refused' end
        local file
        local written,why=pcall(function()
            file=assert(io.open('Mods/M2bNativeBridge/camera-stop.txt','w'))
            assert(file:write('stop\n'))
            local closed,close_error=file:close();file=nil
            assert(closed,close_error)
        end)
        if not written then
            if file then pcall(function() file:close() end) end
            return 'stop_request_error',tostring(why)
        end
        local called,err=pcall(camera_tick)
        if not called then return 'tick_error',tostring(err) end
        return 'tick_returned_native_events_required'
    end
end
