-- Local sensitivity around the unchanged Project OSRM v26.6.5 car profile.
-- Upstream car.lua and its BSD-licensed helpers remain separately pinned inputs.
local car = require('car')
local original_setup = car.setup
car.setup = function()
  local profile = original_setup()
  profile.properties.left_hand_driving = true
  profile.properties.weight_name = 'duration'
  return profile
end
return car
