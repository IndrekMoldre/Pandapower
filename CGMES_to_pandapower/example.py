"""Example: Convert CGMES XML files to pandapower format."""

from convert import CGMES_to_pandapower
import pandapower as pp

net = CGMES_to_pandapower(
    EQ="test_data/EQ_combined.xml",
    TP="test_data/TP.xml"
)
pp.runpp_3ph(net, init="flat")

print(f"Asymmetric loads: {len(net.asymmetric_load)}")
print(f"Buses: {len(net.bus)}")
print(f"Lines: {len(net.line)}")
print(f"Asymmetric loads: {len(net.asymmetric_load)}")
print(f"Transformers: {len(net.trafo)}")

print(net.line[['name', 'from_bus', 'to_bus', 'length_km',
                   'r_ohm_per_km', 'x_ohm_per_km', 'r0_ohm_per_km', 'x0_ohm_per_km']])

if not net.trafo.empty:
    print("\n=== Transformers ===")
    print(net.trafo[['name', 'hv_bus', 'lv_bus', 'sn_mva', 'vn_hv_kv', 'vn_lv_kv', 'vector_group']])

bus_results_with_names = net.res_bus_3ph.merge(
    net.bus[["name"]],  # Only keep the 'name' column from bus table
    left_index=True,    # Match on bus index
    right_index=True
)

print(bus_results_with_names)

print(net.asymmetric_load[["name","p_a_mw","p_b_mw","p_c_mw","q_a_mvar","q_b_mvar","q_c_mvar"]].round(4))

#Network graph generation
import pandapower.plotting.plotly as pplotly
pplotly.simple_plotly(net, filename="network.html")