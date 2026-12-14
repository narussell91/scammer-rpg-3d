shader_type spatial;
render_mode cull_back, diffuse_burley, specular_disabled;

uniform sampler2D albedo : source_color, repeat_enable, filter_linear_mipmap;

void fragment() {
	vec3 world = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec3 color = texture(albedo, UV).rgb * COLOR.rgb;
	// Contact dirt on the lower courses. Vertex tint stays per building.
	float grime = clamp(1.0 - smoothstep(0.05, 1.65, world.y), 0.0, 1.0);
	color = mix(color, color * vec3(0.52, 0.48, 0.44), grime * 0.7);
	ALBEDO = color;
	ROUGHNESS = mix(0.94, 0.98, grime);
}
