shader_type spatial;
render_mode cull_back, diffuse_burley, specular_disabled;

uniform sampler2D albedo : source_color, repeat_enable, filter_linear_mipmap;
uniform sampler2D macro : source_color, repeat_enable, filter_linear_mipmap;
uniform float tile_m = 4.0;
uniform float macro_m = 18.0;
uniform vec3 tint = vec3(1.0);
uniform float roughness_value : hint_range(0.0, 1.0) = 0.95;

void fragment() {
	vec3 world = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec3 detail = texture(albedo, world.xz / tile_m).rgb;
	float wear = texture(macro, world.xz / macro_m).r;
	ALBEDO = detail * tint * (0.84 + 0.32 * wear);
	ROUGHNESS = clamp(roughness_value - (wear - 0.5) * 0.06, 0.82, 1.0);
	// The surveyed triangulation carries noisy normals. Flatten lighting to
	// world up while leaving the vertices, including curb ramps, in place.
	NORMAL = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
}
