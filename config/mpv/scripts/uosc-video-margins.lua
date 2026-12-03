local mp = require('mp')

local properties = {
    l = 'video-margin-ratio-left',
    r = 'video-margin-ratio-right',
    t = 'video-margin-ratio-top',
    b = 'video-margin-ratio-bottom',
}
local original = {}
for edge, property in pairs(properties) do
    original[edge] = mp.get_property_number(property, 0)
end

-- uosc publishes its pinned controls' occupied area as fractions of the window.
mp.observe_property('user-data/osc/margins', 'native', function(_, margins)
    margins = margins or {}
    for edge, property in pairs(properties) do
        local ratio = margins[edge] or 0
        -- uosc 5.13.0 reports the right slider's left edge from the left side.
        if edge == 'r' and ratio > 0 then ratio = 1 - ratio end
        mp.set_property_number(property, math.max(original[edge], ratio))
    end
end)
