"""Generates config.cpp, model.cfg, rvmats, stringtable additions for SUG_Forester.

The item/vehicle definitions are derived from the vanilla CivilianSedan config block (4 doors, hood, trunk,
4 seats) in P:\\DZ\\vehicles\\wheeled\\config.cpp, with names, models, materials and the simulation replaced.
Run with any python 3:  python build_config.py <PBO\\SUG_Forester dir>
"""
import re, sys, os

OUT = sys.argv[1]
# vanilla Bohemia config (P: drive from DayZ Tools); never commit it. Override with SUG_DZ_WHEELED_CONFIG
VAN = os.environ.get('SUG_DZ_WHEELED_CONFIG') or r'P:\DZ\vehicles\wheeled\config.cpp'
text = open(VAN, encoding='utf-8', errors='replace').read()


def block(src, start_pat):
    """Return (start, end) of the brace block that begins at the line matching start_pat."""
    m = re.search(start_pat, src, re.M)
    s = m.start()
    i = src.index('{', m.end())
    depth = 0
    j = i
    while True:
        c = src[j]
        if c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                break
        j += 1
    e = src.index(';', j) + 1
    return s, e


# ---- grab sedan item classes + vehicle class -------------------------------------------------
names = ['CivSedanWheel', 'CivSedanWheel_Ruined', 'CivSedanDoors_Driver', 'CivSedanDoors_CoDriver', 'CivSedanDoors_BackLeft',
         'CivSedanDoors_BackRight', 'CivSedanHood', 'CivSedanTrunk', 'CivilianSedan']
blocks = {}
for n in names:
    s, e = block(text, r'^\tclass %s\s*:' % n)
    blocks[n] = text[s:e]

CLS = {'CivSedanWheel': 'SUG_Forester_Wheel', 'CivSedanWheel_Ruined': 'SUG_Forester_Wheel_Ruined',
       'CivSedanDoors_Driver': 'SUG_Forester_Door_1_1', 'CivSedanDoors_CoDriver': 'SUG_Forester_Door_2_1',
       'CivSedanDoors_BackLeft': 'SUG_Forester_Door_1_2', 'CivSedanDoors_BackRight': 'SUG_Forester_Door_2_2',
       'CivSedanHood': 'SUG_Forester_Hood', 'CivSedanTrunk': 'SUG_Forester_Trunk', 'CivilianSedan': 'SUG_Forester'}
MODEL = {'SUG_Forester_Wheel': 'forester_wheel', 'SUG_Forester_Wheel_Ruined': 'forester_wheel_destroyed',
         'SUG_Forester_Door_1_1': 'forester_door_1_1', 'SUG_Forester_Door_2_1': 'forester_door_2_1',
         'SUG_Forester_Door_1_2': 'forester_door_1_2', 'SUG_Forester_Door_2_2': 'forester_door_2_2',
         'SUG_Forester_Hood': 'forester_hood', 'SUG_Forester_Trunk': 'forester_trunk', 'SUG_Forester': 'forester'}
SLOT = {'CivSedanDriverDoors': 'SUGForester_DriverDoors', 'CivSedanCoDriverDoors': 'SUGForester_CoDriverDoors',
        'CivSedanCargo1Doors': 'SUGForester_Cargo1Doors', 'CivSedanCargo2Doors': 'SUGForester_Cargo2Doors',
        'CivSedanHood': 'SUGForester_Hood', 'CivSedanTrunk': 'SUGForester_Trunk'}
MAT = {
    r'dz\vehicles\wheeled\civiliansedan\data\white\civiliansedan.rvmat': r'SUG_Forester\data\forester_paint.rvmat',
    r'dz\vehicles\wheeled\civiliansedan\data\white\civiliansedan_damage.rvmat': r'SUG_Forester\data\forester_paint_damage.rvmat',
    r'dz\vehicles\wheeled\civiliansedan\data\white\civiliansedan_destruct.rvmat': r'SUG_Forester\data\forester_paint_destruct.rvmat',
    r'dz\vehicles\wheeled\civiliansedan\data\civiliansedan_cr.rvmat': r'SUG_Forester\data\forester_chassis.rvmat',
    r'dz\vehicles\wheeled\civiliansedan\data\civiliansedan_cr_damage.rvmat': r'SUG_Forester\data\forester_chassis_damage.rvmat',
    r'dz\vehicles\wheeled\civiliansedan\data\civiliansedan_cr_destruct.rvmat': r'SUG_Forester\data\forester_chassis_destruct.rvmat',
    r'dz\vehicles\wheeled\civiliansedan\data\glass.rvmat': r'SUG_Forester\data\forester_glass.rvmat',
    r'dz\vehicles\wheeled\civiliansedan\data\glass_destruct.rvmat': r'SUG_Forester\data\forester_glass_destruct.rvmat',
    r'dz\vehicles\wheeled\civiliansedan\data\glass_i.rvmat': r'SUG_Forester\data\forester_glass.rvmat',
    r'dz\vehicles\wheeled\civiliansedan\data\glass_i_damage.rvmat': r'SUG_Forester\data\forester_glass_damage.rvmat',
    r'dz\vehicles\wheeled\civiliansedan\data\glass_i_destruct.rvmat': r'SUG_Forester\data\forester_glass_destruct.rvmat',
    r'dz\vehicles\wheeled\offroadhatchback\data\glass_i_damage.rvmat': r'SUG_Forester\data\forester_glass_damage.rvmat',
    r'dz\vehicles\wheeled\offroadhatchback\data\glass_i_destruct.rvmat': r'SUG_Forester\data\forester_glass_destruct.rvmat',
    r'dz\vehicles\wheeled\offroadhatchback\data\headlights_glass.rvmat': r'SUG_Forester\data\forester_lights.rvmat',
    r'dz\vehicles\wheeled\offroadhatchback\data\offroadhatchback_lights.rvmat': r'SUG_Forester\data\forester_taillights.rvmat',
    r'dz\vehicles\wheeled\civiliansedan\data\Sedan_TailLights.rvmat': r'SUG_Forester\data\forester_taillights.rvmat',
    r'dz\vehicles\wheeled\civiliansedan\data\Sedan_TailLights_e.rvmat': r'SUG_Forester\data\forester_taillights_e.rvmat',
    r'dz\vehicles\wheeled\civiliansedan\data\civiliansedan_lights.rvmat': r'SUG_Forester\data\forester_lights_e.rvmat',
    r'dz\vehicles\wheeled\civiliansedan\data\civiliansedan.rvmat': r'SUG_Forester\data\forester_paint.rvmat',
    r'dz\vehicles\wheeled\civiliansedan\data\civiliansedan_int2e_.rvmat': r'SUG_Forester\data\forester_dashboard_on.rvmat',
    r'dz\vehicles\wheeled\civiliansedan\data\civiliansedan_int2e_off.rvmat': r'SUG_Forester\data\forester_dashboard.rvmat',
}
STR = {}


def transform(b):
    # slots
    for k, v in SLOT.items():
        b = b.replace('"%s"' % k, '"%s"' % v)
    b = re.sub(r'"CivSedanWheel_(\d_\d)"', r'"SUGForester_Wheel_\1"', b)
    # spare wheel slot is not used
    b = re.sub(r',?\s*\n\s*"CivSedanWheel_Spare_1"', '', b)
    # materials (case-insensitive paths)
    def mrep(m):
        p = m.group(1)
        for k, v in MAT.items():
            if k.lower() == p.lower():
                return '"%s"' % v
        return m.group(0)
    b = re.sub(r'"(dz\\vehicles\\wheeled\\(?:civiliansedan|offroadhatchback)\\data\\[^"]+?\.rvmat)"', mrep, b, flags=re.I)
    b = re.sub(r'(\w+Mat(?:On|Off))="([^"]+)"', lambda m: '%s="%s"' % (m.group(1), MAT.get(m.group(2), MAT.get(next((k for k in MAT if k.lower() == m.group(2).lower()), ''), m.group(2)))), b)
    return b


out_classes = []
for n in names:
    b = transform(blocks[n])
    # class names (longest first)
    for k in sorted(CLS, key=len, reverse=True):
        b = re.sub(r'\b%s\b' % re.escape(k), CLS[k], b)
    out_classes.append((CLS[n], b))

# per-class model paths and display names ---------------------------------------------------------------
final = {}
for cname, b in out_classes:
    b = re.sub(r'model="[^"]*"', 'model="\\\\SUG_Forester\\\\vehicles\\\\%s.p3d"' % MODEL[cname], b, count=1)
    # strings -> own keys
    b = re.sub(r'\$STR_[A-Za-z0-9_]*(Sedan|Doors_\w+?|Hood|Trunk|Wheel)\d?(?=")', lambda m: m.group(0), b)
    final[cname] = b

# drop the 'parent' of the vehicle class and write our own header --------------------------------------
veh = final['SUG_Forester']
veh = veh.replace('class SUG_Forester: CarScript', 'class SUG_Forester: CarScript', 1)

# ---- replace SimulationModule --------------------------------------------------------------------------
sim = '''class SimulationModule: SimulationModule
		{
			class Steering
			{
				maxSteeringAngle=30;
				increaseSpeed[]={0,40,30,20,100,5};
				decreaseSpeed[]={0,80,60,40,90,20};
				centeringSpeed[]={0,0,15,25,60,40,100,60};
			};
			class Throttle
			{
				reactionTime=0.7;
				defaultThrust=0.85;
				gentleThrust=0.65;
				turboCoef=4;
				gentleCoef=0.75;
			};
			class Brake
			{
				pressureBySpeed[]={0,0.85,10,0.7,20,0.55,40,0.45,60,0.45,80,0.48,100,0.55,120,0.7};
				gentleCoef=0.6;
				minPressure=0.2;
				reactionTime=0.3;
				driverless=0.1;
			};
			class Aerodynamics
			{
				frontalArea=2.4;
				dragCoefficient=0.52;
				downforceCoefficient=0.3;
				downforceOffset[]={0,0.4,0};
			};
			drive="DRIVE_AWD";
			class Engine
			{
				torqueCurve[]={600,0,900,120,2500,350,3500,400,4500,380,6800,200,7200,0};
				inertia=0.16;
				frictionTorque=110;
				rollingFriction=0.6;
				viscousFriction=0.5;
				rpmIdle=900;
				rpmMin=1000;
				rpmClutch=2000;
				rpmRedline=6800;
			};
			class Clutch
			{
				maxTorqueTransfer=480;
				uncoupleTime=0.25;
				coupleTime=0.4;
			};
			class Gearbox
			{
				type="GEARBOX_MANUAL";
				// SF5 S/tb 5MT (see docs/physics-analysis.md); was reverse=3.526, ratios[]={3.2,2.1,1.5,1.15,0.95,0.8}
				reverse=3.416;
				ratios[]={3.454,1.947,1.366,0.972,0.738};
			};
			class CentralDifferential
			{
				// 1.0 = no transfer reduction, so the total ratio is gear x axle in every interpretation; was 1.5
				ratio=1.0;
				type="DIFFERENTIAL_LOCKED";
			};
			class Axles: Axles
			{
				class Front: Front
				{
					maxBrakeTorque=2600;
					maxHandbrakeTorque=2500;
					wheelHubMass=12;
					wheelHubRadius=0.25;
					class Differential
					{
						// real final drive 4.444 x wheel radius 0.589/0.3322 (215/60R16) = 7.88; was 3.9
						ratio=7.88;
						type="DIFFERENTIAL_OPEN";
					};
					class Suspension
					{
						stiffness=52000;
						compression=2400;
						damping=8200;
						travelMaxUp=0.115;
						travelMaxDown=0.108;
					};
					class Wheels: Wheels
					{
						class Left: Left
						{
							animDamper="damper_1_1";
							inventorySlot="SUGForester_Wheel_1_1";
						};
						class Right: Right
						{
							animDamper="damper_2_1";
							inventorySlot="SUGForester_Wheel_2_1";
						};
					};
				};
				class Rear: Rear
				{
					maxBrakeTorque=1700;
					maxHandbrakeTorque=3500;
					wheelHubMass=12;
					wheelHubRadius=0.25;
					class Differential
					{
						// real final drive 4.444 x wheel radius 0.589/0.3322 (215/60R16) = 7.88; was 3.9
						ratio=7.88;
						type="DIFFERENTIAL_OPEN";
					};
					class Suspension
					{
						stiffness=52000;
						compression=2500;
						damping=8400;
						travelMaxUp=0.206;
						travelMaxDown=0.138;
					};
					class Wheels: Wheels
					{
						class Left: Left
						{
							animDamper="damper_1_2";
							inventorySlot="SUGForester_Wheel_1_2";
						};
						class Right: Right
						{
							animDamper="damper_2_2";
							inventorySlot="SUGForester_Wheel_2_2";
						};
					};
				};
			};
		};'''
s, e = block(veh, r'class SimulationModule\s*:')
veh = veh[:s] + sim + veh[e:]

# animation sources: dampers initPhase = down/(up+down)
veh = re.sub(r'(class damper_1_1\s*\{[^}]*initPhase=)[0-9.]+', r'\g<1>0.4843', veh)
veh = re.sub(r'(class damper_1_2\s*\{[^}]*initPhase=)[0-9.]+', r'\g<1>0.4012', veh)

# light selections and materials ---------------------------------------------------------------------------
veh = veh.replace('"light_1_1"', '"light_left"').replace('"light_2_1"', '"light_right"')
HM = ['forester_lights', 'forester_lights', 'forester_taillights', 'forester_taillights', 'forester_taillights', 'forester_taillights',
      'forester_taillights', 'forester_taillights', 'forester_dashboard'] + ['forester_paint'] * 8
mats = ',\n\t\t\t'.join('"SUG_Forester\\\\data\\\\%s.rvmat"' % m for m in HM).replace('\\\\', '\\')
veh = re.sub(r'hiddenSelectionsTextures\[\]=\s*\{[^}]*\};', 'hiddenSelectionsTextures[]=\n\t\t{\n\t\t\t' + ',\n\t\t\t'.join(['""'] * 17) + '\n\t\t};', veh, count=1)
_mat_block = 'hiddenSelectionsMaterials[]=\n\t\t{\n\t\t\t' + mats + '\n\t\t};'
veh = re.sub(r'hiddenSelectionsMaterials\[\]=\s*\{[^}]*\};', lambda m: _mat_block, veh, count=1)
veh = veh.replace('fuelCapacity=55;', 'fuelCapacity=60;').replace('fuelConsumption=13;', 'fuelConsumption=12;')

# string keys -------------------------------------------------------------------------------------------
KEYS = {'$STR_CivilianSedan0': '$STR_SUG_Forester_Name', '$STR_CivilianSedan1': '$STR_SUG_Forester_Desc'}
for k, v in KEYS.items():
    veh = veh.replace(k, v)
# item strings: CivSedanDoors_Driver0 -> SUG_Forester_Door_1_10 ... keep the numeric suffixes
def strmap(b, cls):
    return re.sub(r'\$STR_[A-Za-z]+(?:Doors_\w+?|Hood|Trunk|Wheel)([01])"', lambda m: '$STR_%s%s"' % (cls, m.group(1)), b)


for cname in list(final):
    if cname == 'SUG_Forester':
        continue
    final[cname] = strmap(final[cname], cname)

final['SUG_Forester_Wheel'] = (final['SUG_Forester_Wheel']
    .replace('radiusByDamage[]={0,0.34,0.30000001,0.30000001,0.99980003,0.25,0.99989998,0.2};', 'radiusByDamage[]={0,0.589,0.3,0.52,0.9998,0.43,0.9999,0.35};')
    .replace('radius=0.34;', 'radius=0.589;').replace('width=0.14;', 'width=0.404;').replace('tyreRollResistance=0.0080000004;', 'tyreRollResistance=0.012;'))
final['SUG_Forester_Wheel_Ruined'] = (final['SUG_Forester_Wheel_Ruined']
    .replace('radius=0.23800001;', 'radius=0.41;').replace('width=0.18000001;', 'width=0.404;'))
# the vanilla ruined wheel has no descriptionShort (it would inherit the intact wheel's text): wire our own key
if 'descriptionShort=' not in final['SUG_Forester_Wheel_Ruined']:
    final['SUG_Forester_Wheel_Ruined'] = re.sub(r'(\n(\t+)displayName="\$STR_SUG_Forester_Wheel_Ruined0";)',
                                                r'\1\n\2descriptionShort="$STR_SUG_Forester_Wheel_Ruined1";',
                                                final['SUG_Forester_Wheel_Ruined'], count=1)
veh = veh.replace('frontReflectorMatOff="SUG_Forester\\data\\forester_paint.rvmat"', 'frontReflectorMatOff="SUG_Forester\\data\\forester_lights.rvmat"')
final['SUG_Forester'] = veh

# ---- stringtable --------------------------------------------------------------------------------------
STRTAB = {
    'STR_SUG_Forester_Name': ('Subaru Forester SF5 Turbo', 'Subaru Forester SF5 Turbo'),
    'STR_SUG_Forester_Desc': ('A five-door turbo AWD wagon.', 'Пятидверный полноприводный турбо-универсал.'),
}
ITEMS = {'SUG_Forester_Wheel': ('Forester Wheel', 'Колесо Forester', 'A wheel with tyre for the Subaru Forester.', 'Колесо с шиной для Subaru Forester.'),
         'SUG_Forester_Wheel_Ruined': ('Forester Wheel (ruined)', 'Колесо Forester (убито)', 'A ruined wheel.', 'Убитое колесо.'),
         'SUG_Forester_Door_1_1': ('Forester Driver Door', 'Левая передняя дверь Forester', 'Front left door of the Forester.', 'Левая передняя дверь Forester.'),
         'SUG_Forester_Door_2_1': ('Forester Co-Driver Door', 'Правая передняя дверь Forester', 'Front right door of the Forester.', 'Правая передняя дверь Forester.'),
         'SUG_Forester_Door_1_2': ('Forester Rear Left Door', 'Левая задняя дверь Forester', 'Rear left door of the Forester.', 'Левая задняя дверь Forester.'),
         'SUG_Forester_Door_2_2': ('Forester Rear Right Door', 'Правая задняя дверь Forester', 'Rear right door of the Forester.', 'Правая задняя дверь Forester.'),
         'SUG_Forester_Hood': ('Forester Hood', 'Капот Forester', 'Hood of the Forester.', 'Капот Forester.'),
         'SUG_Forester_Trunk': ('Forester Tailgate', 'Задняя дверь (багажник) Forester', 'Tailgate of the Forester.', 'Задняя дверь Forester.')}
for k, (en, ru, den, dru) in ITEMS.items():
    STRTAB['STR_%s0' % k] = (en, ru)
    STRTAB['STR_%s1' % k] = (den, dru)
for slot, (en, ru) in {'SUGForester_Wheel': ('Wheel', 'Колесо'), 'SUGForester_Door': ('Door', 'Дверь'),
                       'SUGForester_Hood': ('Hood', 'Капот'), 'SUGForester_Trunk': ('Tailgate', 'Задняя дверь')}.items():
    STRTAB['STR_%s' % slot] = (en, ru)
hdr = '"Language","original","english","russian","czech","german","polish","italian","spanish","french","chinese","japanese","portuguese","chinesesimp"\n'
rows = ''
for k, (en, ru) in STRTAB.items():
    rows += '"%s","%s","%s","%s","%s","%s","%s","%s","%s","%s","%s","%s","%s","%s"\n' % ((k, en, en, ru) + (en,) * 10)
open(os.path.join(OUT, 'stringtable.csv'), 'w', encoding='utf-8-sig').write(hdr + rows)

# ---- CfgSlots ------------------------------------------------------------------------------------------
slots = ''
for sl, disp, icon, sel in [
        ('SUGForester_DriverDoors', 'STR_SUGForester_Door', 'doorfront', None),
        ('SUGForester_CoDriverDoors', 'STR_SUGForester_Door', 'doorfront', None),
        ('SUGForester_Cargo1Doors', 'STR_SUGForester_Door', 'doorrear', None),
        ('SUGForester_Cargo2Doors', 'STR_SUGForester_Door', 'doorrear', None),
        ('SUGForester_Hood', 'STR_SUGForester_Hood', 'hood', None),
        ('SUGForester_Trunk', 'STR_SUGForester_Trunk', 'trunk', None),
        ('SUGForester_Wheel_1_1', 'STR_SUGForester_Wheel', 'wheel', 'wheel_1_1'),
        ('SUGForester_Wheel_1_2', 'STR_SUGForester_Wheel', 'wheel', 'wheel_1_2'),
        ('SUGForester_Wheel_2_1', 'STR_SUGForester_Wheel', 'wheel', 'wheel_2_1'),
        ('SUGForester_Wheel_2_2', 'STR_SUGForester_Wheel', 'wheel', 'wheel_2_2')]:
    slots += '\tclass Slot_%s\n\t{\n\t\tname="%s";\n\t\tdisplayName="#%s";\n' % (sl, sl, disp)
    if sel:
        slots += '\t\tselection="%s";\n' % sel
    slots += '\t\tghostIcon="set:dayz_inventory image:%s";\n\t};\n' % icon

# ---- config.cpp ----------------------------------------------------------------------------------------
cfg = '''// SUG_Forester 0.2 - generated by scripts\\mlod-tools\\build_config.py
class CfgPatches
{
	class SUG_Forester
	{
		units[]={"SUG_Forester"};
		weapons[]={};
		requiredVersion=0.1;
		requiredAddons[]={"DZ_Data","DZ_Scripts","DZ_Vehicles_Wheeled","DZ_Vehicles_Parts"};
	};
};

class CfgMods
{
	class SUG_Forester
	{
		dir="SUG_Forester";
		name="SUG Forester";
		credits="SUG";
		author="SUG";
		authorID="0";
		version="0.2";
		extra=0;
		type="mod";
		dependencies[]={"World"};
		class defs
		{
			class worldScriptModule
			{
				value="";
				files[]={"SUG_Forester/scripts/4_World"};
			};
		};
	};
};

class CfgSlots
{
''' + slots + '''};

// Proxy model -> inventory slot mapping, so attached parts are drawn on the car (pattern of Expansion UAZ and
// other released vehicle mods). ProxyVehiclePart is declared by vanilla; class name = "Proxy" + p3d file name.
class CfgNonAIVehicles
{
	class ProxyVehiclePart;
	class Proxyforester_wheel: ProxyVehiclePart
	{
		model="\\SUG_Forester\\vehicles\\forester_wheel.p3d";
		inventorySlot[]={"SUGForester_Wheel_1_1","SUGForester_Wheel_1_2","SUGForester_Wheel_2_1","SUGForester_Wheel_2_2"};
	};
	class Proxyforester_wheel_destroyed: ProxyVehiclePart
	{
		model="\\SUG_Forester\\vehicles\\forester_wheel_destroyed.p3d";
		inventorySlot[]={"SUGForester_Wheel_1_1","SUGForester_Wheel_1_2","SUGForester_Wheel_2_1","SUGForester_Wheel_2_2"};
	};
	class Proxyforester_door_1_1: ProxyVehiclePart
	{
		model="\\SUG_Forester\\vehicles\\forester_door_1_1.p3d";
		inventorySlot[]={"SUGForester_DriverDoors"};
	};
	class Proxyforester_door_2_1: ProxyVehiclePart
	{
		model="\\SUG_Forester\\vehicles\\forester_door_2_1.p3d";
		inventorySlot[]={"SUGForester_CoDriverDoors"};
	};
	class Proxyforester_door_1_2: ProxyVehiclePart
	{
		model="\\SUG_Forester\\vehicles\\forester_door_1_2.p3d";
		inventorySlot[]={"SUGForester_Cargo1Doors"};
	};
	class Proxyforester_door_2_2: ProxyVehiclePart
	{
		model="\\SUG_Forester\\vehicles\\forester_door_2_2.p3d";
		inventorySlot[]={"SUGForester_Cargo2Doors"};
	};
	class Proxyforester_hood: ProxyVehiclePart
	{
		model="\\SUG_Forester\\vehicles\\forester_hood.p3d";
		inventorySlot[]={"SUGForester_Hood"};
	};
	class Proxyforester_trunk: ProxyVehiclePart
	{
		model="\\SUG_Forester\\vehicles\\forester_trunk.p3d";
		inventorySlot[]={"SUGForester_Trunk"};
	};
};

class CfgVehicles
{
	class Inventory_Base;
	class CarWheel: Inventory_Base
	{
		class DamageSystem
		{
			class GlobalHealth
			{
				class Health;
			};
		};
	};
	class CarDoor: Inventory_Base
	{
		class DamageSystem
		{
			class GlobalHealth
			{
				class Health;
			};
			class DamageZones
			{
				class Window
				{
					class Health;
				};
				class Doors
				{
					class Health;
				};
			};
		};
	};
	class Car;
	class CarScript: Car
	{
		class Crew
		{
			class Driver;
			class CoDriver;
		};
		class SimulationModule
		{
			class Axles
			{
				class Front
				{
					class Wheels
					{
						class Left;
						class Right;
					};
				};
				class Rear
				{
					class Wheels
					{
						class Left;
						class Right;
					};
				};
			};
		};
		class AnimationSources;
	};

'''
# the vanilla blocks refer to GlobalHealth/DamageZones etc. via 'class DamageSystem: DamageSystem' (inheritance from CarDoor)
for cname in ['SUG_Forester_Wheel', 'SUG_Forester_Wheel_Ruined', 'SUG_Forester_Door_1_1', 'SUG_Forester_Door_2_1', 'SUG_Forester_Door_1_2',
              'SUG_Forester_Door_2_2', 'SUG_Forester_Hood', 'SUG_Forester_Trunk', 'SUG_Forester']:
    cfg += final[cname] + '\n'
cfg += '};\n'
# vehicle: parent classes referenced by the sedan block must be external-declared; sedan used 'Crew: Crew' etc. from CarScript
cfg = cfg.replace('class SUG_Forester: CarScript\n\t{', 'class SUG_Forester: CarScript\n\t{', 1)
NIVA = os.environ.get('NIVA_WHEELS') == '1'
if NIVA:
    cfg = cfg.replace('SUGForester_Wheel_', 'NivaWheel_')
    for pat in (r'^\tclass SUG_Forester_Wheel_Ruined\s*:', r'^\tclass SUG_Forester_Wheel\s*:', r'^\tclass Slot_NivaWheel_1_1\b', r'^\tclass Slot_NivaWheel_1_2\b', r'^\tclass Slot_NivaWheel_2_1\b', r'^\tclass Slot_NivaWheel_2_2\b'):
        s, e = block(cfg, pat)
        cfg = cfg[:s] + cfg[e:]
open(os.path.join(OUT, 'config.cpp'), 'w', encoding='utf-8').write(cfg)
print('config.cpp written (%d bytes)' % len(cfg))

# ---- rvmats --------------------------------------------------------------------------------------------
D = os.path.join(OUT, 'data')
os.makedirs(D, exist_ok=True)
UVT = '\tclass uvTransform\n\t{\n\t\taside[]={1,0,0};\n\t\tup[]={0,1,0};\n\t\tdir[]={0,0,1};\n\t\tpos[]={0,0,0};\n\t};\n'


def stage(i, tex):
    if tex.startswith('#(ai,64,64,1)fresnel'):
        # the fresnel stage is a procedural lookup, not a UV-mapped texture: uvSource="none" and no uvTransform,
        # as in Bohemia's DayZ-Samples (Test_ClothingRetexture/data/gorka_normal.rvmat)
        return 'class Stage%d\n{\n\ttexture="%s";\n\tuvSource="none";\n};\n' % (i, tex)
    return 'class Stage%d\n{\n\ttexture="%s";\n\tuvSource="tex";\n%s};\n' % (i, tex, UVT)


def rvmat(name, nohq, smdi, as_=None, col=None, spec=(0.35, 0.35, 0.35, 1), power=120, amb=(1, 1, 1, 1), dif=(1, 1, 1, 1), emm=(0, 0, 0, 1), extra='', fres=(0.5, 0.7)):
    s = 'ambient[]={%s};\ndiffuse[]={%s};\nforcedDiffuse[]={0,0,0,0};\nemmisive[]={%s};\nspecular[]={%s};\nspecularPower=%g;\nPixelShaderID="Super";\nVertexShaderID="Super";\n' % (
        ','.join(map(str, amb)), ','.join(map(str, dif)), ','.join(map(str, emm)), ','.join(map(str, spec)), power)
    s += extra
    if col:
        s += stage(0, col)
    s += stage(1, nohq if nohq else '#(argb,8,8,3)color(0.5,0.5,1,1,NOHQ)')
    s += stage(2, '#(argb,8,8,3)color(0.5,0.5,0.5,1,DT)')
    s += stage(3, '#(argb,8,8,3)color(0,0,0,0,MC)')
    s += stage(4, as_ if as_ else '#(argb,8,8,3)color(1,1,1,1,AS)')
    s += stage(5, smdi if smdi else '#(argb,8,8,3)color(1,1,1,1,SMDI)')
    s += stage(6, '#(ai,64,64,1)fresnel(%g,%g)' % fres)
    s += stage(7, 'dz\\data\\data\\env_land_co.paa')
    open(os.path.join(D, name + '.rvmat'), 'w').write(s)


W = 'SUG_Forester\\data\\'
rvmat('forester_paint', W + 'forester_paint_nohq.paa', W + 'forester_paint_smdi.paa', spec=(0.55, 0.55, 0.6, 1), power=240)
rvmat('forester_paint_damage', W + 'forester_paint_nohq.paa', W + 'forester_paint_smdi.paa', col=W + 'forester_paint_damage_co.paa', spec=(0.3, 0.3, 0.3, 1), power=120)
rvmat('forester_paint_destruct', W + 'forester_paint_nohq.paa', W + 'forester_paint_smdi.paa', col=W + 'forester_paint_destruct_co.paa', spec=(0.1, 0.1, 0.1, 1), power=40)
rvmat('forester_chassis', W + 'forester_chassis_nohq.paa', W + 'forester_chassis_smdi.paa', spec=(0.2, 0.2, 0.2, 1), power=60)
rvmat('forester_chassis_damage', W + 'forester_chassis_nohq.paa', W + 'forester_chassis_smdi.paa', spec=(0.15, 0.15, 0.15, 1), power=40)
rvmat('forester_chassis_destruct', W + 'forester_chassis_nohq.paa', W + 'forester_chassis_smdi.paa', col=W + 'forester_chassis_destruct_co.paa', spec=(0.05, 0.05, 0.05, 1), power=20)
rvmat('forester_interior', W + 'forester_interior_nohq.paa', W + 'forester_interior_smdi.paa', as_=W + 'forester_interior_as.paa', spec=(0.15, 0.15, 0.15, 1), power=30)
# light_dashboard = the instrument cluster faces, textured with forester_gauges_co (own UV atlas), so the interior
# atlas normal/smdi/ambient-shadow maps must NOT be used here (they would be sampled with the gauge UVs): flat defaults
rvmat('forester_dashboard', None, None, spec=(0.08, 0.08, 0.08, 1), power=30)
rvmat('forester_dashboard_on', None, None, spec=(0.08, 0.08, 0.08, 1), power=30, emm=(0.9, 0.55, 0.1, 6))
glass_extra = 'renderFlags[]=\n{\n\t"noZwrite"\n};\n'
for nm, co in [('forester_glass', None), ('forester_glass_damage', None), ('forester_glass_destruct', None)]:
    rvmat(nm, None, W + 'forester_glass_smdi.paa', amb=(0.75, 0.75, 0.75, 0.125),
          dif=(0.3, 0.3, 0.3, 0.5 if nm == 'forester_glass' else 0.7), spec=(0.17, 0.17, 0.17, 1), power=2500, extra=glass_extra, fres=(2.86, 0.1),
          col=(W + 'forester_glass_ca.paa' if nm != 'forester_glass_destruct' else W + 'forester_glass_destruct_ca.paa'))
rvmat('forester_tyre', W + 'forester_tyre_nohq.paa', W + 'forester_tyre_smdi.paa', spec=(0.1, 0.1, 0.1, 1), power=20)
rvmat('forester_rim', W + 'forester_rim_nohq.paa', W + 'forester_rim_smdi.paa', spec=(0.6, 0.65, 0.7, 1), power=120)
# light materials (solid colours, no UV dependence)
rvmat('forester_lights', None, None, col='#(argb,8,8,3)color(0.85,0.88,0.9,0.3,CA)', spec=(0.5, 0.5, 0.5, 1), power=500)
rvmat('forester_lights_e', None, None, col='#(argb,8,8,3)color(1,0.95,0.8,1,CA)', emm=(1, 0.95, 0.8, 50), spec=(0.1, 0.1, 0.1, 0.1), power=80)
rvmat('forester_taillights', None, None, col='#(argb,8,8,3)color(0.35,0.03,0.03,1,CA)', spec=(0.3, 0.3, 0.3, 1), power=200)
rvmat('forester_taillights_e', None, None, col='#(argb,8,8,3)color(1,0.1,0.05,1,CA)', emm=(1, 0.1, 0.05, 30), spec=(0.1, 0.1, 0.1, 0.1), power=80)

# ---- model.cfg -----------------------------------------------------------------------------------------
SECTIONS = ['light_left', 'light_right', 'light_brake_1_2', 'light_brake_2_2', 'light_reverse_1_2', 'light_reverse_2_2', 'light_1_2',
            'light_2_2', 'light_dashboard', 'dmgZone_chassis', 'dmgZone_front', 'dmgZone_back', 'dmgZone_roof', 'dmgZone_fender_1_1',
            'dmgZone_fender_1_2', 'dmgZone_fender_2_1', 'dmgZone_fender_2_2', 'dmgZone_windowFront', 'dmgZone_windowBack']
secs = ',\n\t\t\t'.join('"%s"' % s for s in SECTIONS)
mc = '''// model.cfg - generated by scripts\\mlod-tools\\build_config.py
class CfgSkeletons
{
	class Default
	{
		isDiscrete=1;
		skeletonInherit="";
		skeletonBones[]={};
	};
	class SUG_Forester_Skeleton: Default
	{
		skeletonInherit="";
		skeletonBones[]=
		{
			"damper_1_1","",
			"damper_2_1","",
			"damper_1_2","",
			"damper_2_2","",
			"steering_hub_1_1","damper_1_1",
			"steering_hub_2_1","damper_2_1",
			"wheel_1_1","steering_hub_1_1",
			"wheel_2_1","steering_hub_2_1",
			"wheel_1_2","damper_1_2",
			"wheel_2_2","damper_2_2",
			"doors_driver","",
			"doors_codriver","",
			"doors_cargo1","",
			"doors_cargo2","",
			"doors_hood","",
			"doors_trunk","",
			"crewDriver","",
			"crewCoDriver","",
			"crewCargo1","",
			"crewCargo2","",
			"battery","",
			"radiator","",
			"engine","",
			"sparkplug","",
			"Reflector_1_1","",
			"Reflector_2_1",""
		};
	};
};
class CfgModels
{
	class Default
	{
		sections[]={};
		sectionsInherit="";
		skeletonName="";
	};
	class forester: Default
	{
		skeletonName="SUG_Forester_Skeleton";
		sections[]=
		{
			%s
		};
		class Animations
		{
			class damper_1_1
			{
				type="translation";
				source="damper_1_1";
				selection="damper_1_1";
				axis="damper_1_1_axis";
				memory=1;
				minValue=0;
				maxValue=1;
				offset0=-0.108;
				offset1=0.115;
			};
			class damper_2_1: damper_1_1
			{
				source="damper_2_1";
				selection="damper_2_1";
				axis="damper_2_1_axis";
			};
			class damper_1_2
			{
				type="translation";
				source="damper_1_2";
				selection="damper_1_2";
				axis="damper_1_2_axis";
				memory=1;
				minValue=0;
				maxValue=1;
				offset0=-0.138;
				offset1=0.206;
			};
			class damper_2_2: damper_1_2
			{
				source="damper_2_2";
				selection="damper_2_2";
				axis="damper_2_2_axis";
			};
			class steering_hub_1_1
			{
				type="rotationY";
				source="turnFrontLeft";
				selection="steering_hub_1_1";
				axis="steer_hub_1_1_axis";
				memory=1;
				minValue=-1;
				maxValue=1;
				angle0=0.5236;
				angle1=-0.5236;
			};
			class steering_hub_2_1: steering_hub_1_1
			{
				source="turnFrontRight";
				selection="steering_hub_2_1";
				axis="steer_hub_2_1_axis";
			};
			class wheel_1_1_rot
			{
				type="rotation";
				source="wheelFrontLeft";
				selection="wheel_1_1";
				axis="wheel_1_1_axis";
				memory=1;
				sourceAddress="loop";
				minValue=0;
				maxValue=1;
				angle0=0;
				angle1=6.2831855;
			};
			class wheel_2_1_rot: wheel_1_1_rot
			{
				source="wheelFrontRight";
				selection="wheel_2_1";
				axis="wheel_2_1_axis";
			};
			class wheel_1_2_rot: wheel_1_1_rot
			{
				source="wheelBackLeft";
				selection="wheel_1_2";
				axis="wheel_1_2_axis";
			};
			class wheel_2_2_rot: wheel_1_1_rot
			{
				source="wheelBackRight";
				selection="wheel_2_2";
				axis="wheel_2_2_axis";
			};
			class DoorsDriver
			{
				type="rotation";
				source="DoorsDriver";
				selection="doors_driver";
				axis="axis_doors_driver";
				memory=1;
				minValue=0;
				maxValue=1;
				angle0=0;
				angle1=1.0472;
			};
			class DoorsCoDriver: DoorsDriver
			{
				source="DoorsCoDriver";
				selection="doors_codriver";
				axis="axis_doors_codriver";
				angle1=-1.0472;
			};
			class DoorsCargo1: DoorsDriver
			{
				source="DoorsCargo1";
				selection="doors_cargo1";
				axis="axis_doors_cargo1";
			};
			class DoorsCargo2: DoorsDriver
			{
				source="DoorsCargo2";
				selection="doors_cargo2";
				axis="axis_doors_cargo2";
				angle1=-1.0472;
			};
			class DoorsHood: DoorsDriver
			{
				source="DoorsHood";
				selection="doors_hood";
				axis="axis_doors_hood";
				angle1=0.9599;
			};
			class DoorsTrunk: DoorsDriver
			{
				source="DoorsTrunk";
				selection="doors_trunk";
				axis="axis_doors_trunk";
				angle1=-1.2217;
			};
		};
	};
''' % secs
for key in ['door_1_1', 'door_2_1', 'door_1_2', 'door_2_2', 'hood', 'trunk']:
    mc += '\tclass forester_%s: Default\n\t{\n\t\tsections[]={"dmgZone_doors","dmgZone_window"};\n\t};\n' % key
mc += '\tclass forester_wheel: Default\n\t{\n\t};\n\tclass forester_wheel_destroyed: Default\n\t{\n\t};\n};\n'
if NIVA:
    mc = mc.replace('SUGForester_Wheel_', 'NivaWheel_')
open(os.path.join(OUT, 'model.cfg'), 'w').write(mc)
print('model.cfg + rvmats written')
