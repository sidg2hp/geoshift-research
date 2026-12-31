# CropNet acquisition recovery

Keep the same eight state-years, source files, model and nominal windows from
the original pilot. If the first acquisition stops, retain the original
registration and every completed state-year. The recovery is a separate
acquisition attempt. Checkpoint each complete CSV before processing and check
its fixed size and hash on replay. Check image eligibility in frozen hash
order and stop testing additional counties once twelve qualify. This is
equivalent to filtering the entire weather-eligible roster and retaining its
first twelve. Use at most two state-year workers, persistent HTTPS
connections, strict ranged HDF5 requests, and the same per-object caps.
Report any duplication and the interruption mechanism. Do not add state-years
or increase the modeling roster threshold to compensate for availability.
