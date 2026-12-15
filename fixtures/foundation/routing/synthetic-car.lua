-- Synthetic acceptance profile, not an empirical car-speed model.
-- Each admitted two-node way declares its whole-way cost in dhe:duration_s.
-- OSRM, not this profile, searches paths and applies OSM turn restrictions.
api_version = 4

function setup()
  return {
    properties = {
      weight_name = 'duration',
      weight_precision = 1,
      continue_straight_at_waypoint = true,
      max_speed_for_map_matching = 50,
      use_turn_restrictions = true
    },
    restrictions = {'motorcar', 'motor_vehicle', 'vehicle'}
  }
end

function process_node(profile, node, result)
end

function process_way(profile, way, result)
  if way:get_value_by_key('highway') ~= 'residential' then return end
  local access = way:get_value_by_key('access')
  local motor = way:get_value_by_key('motor_vehicle')
  if access == 'no' or access == 'private' or motor == 'no' then return end
  local duration = tonumber(way:get_value_by_key('dhe:duration_s'))
  if duration == nil or duration <= 0 then
    error('Synthetic profile requires positive dhe:duration_s on every admitted way')
  end
  result.name = way:get_value_by_key('name') or ''
  result.duration = duration
  result.forward_mode = mode.driving
  result.backward_mode = mode.driving
  local oneway = way:get_value_by_key('oneway')
  if oneway == 'yes' or oneway == '1' or oneway == 'true' then
    result.backward_mode = mode.inaccessible
  elseif oneway == '-1' then
    result.forward_mode = mode.inaccessible
  end
end

function process_turn(profile, turn)
  turn.duration = 0
  turn.weight = 0
end

return {
  setup = setup,
  process_node = process_node,
  process_way = process_way,
  process_turn = process_turn
}
