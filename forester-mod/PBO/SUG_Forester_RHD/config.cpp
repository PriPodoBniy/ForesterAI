// SUG_Forester_RHD - right-hand-drive Subaru Forester SF5, own PBO (prefix SUG_Forester_RHD), shipped in the same mod folder @SUG_Forester.
// Needs SUG_Forester.pbo (vehicle class, slots, parts, CfgNonAIVehicles proxies, textures/rvmats in \SUG_Forester\data)
// and SUG_Forester_Sounds (it patches class SUG_Forester; requiredAddons makes sure the patch is in before we inherit).
// Hand-maintained (small). model.cfg next to it is generated: build_config.py --rhd.
//
// Only the model differs from SUG_Forester. forester_rhd.p3d keeps every selection and memory point NAME of forester.p3d,
// so everything inherited stays valid as it is:
//   Crew Driver   (CarScript): actionSel seat_driver, proxyPos crewDriver, getInPos/Dir pos_driver(_dir)   -> now car's RIGHT
//   Crew CoDriver (CarScript): seat_codriver, crewCoDriver, pos_codriver(_dir)                           -> now car's LEFT
//   Cargo1/Cargo2 (SUG_Forester): rear seats, unchanged
//   attachments / slots / doors: SUGForester_DriverDoors is still the LEFT front door (doors_driver, DoorsDriver),
//   SUGForester_CoDriverDoors the RIGHT one. Which door belongs to which seat is swapped in the script
//   (scripts/4_World/SUG_Forester_RHD.c), not here.
//   SimulationModule, AnimationSources, hiddenSelections, Sounds: inherited unchanged (same selection names).
class CfgPatches
{
	class SUG_Forester_RHD
	{
		units[]={"SUG_Forester_RHD"};
		weapons[]={};
		requiredVersion=0.1;
		requiredAddons[]={"SUG_Forester","SUG_Forester_Sounds"};
	};
};

class CfgMods
{
	class SUG_Forester_RHD
	{
		dir="SUG_Forester_RHD";
		name="SUG Forester RHD";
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
				files[]={"SUG_Forester_RHD/scripts/4_World"};
			};
		};
	};
};

class CfgVehicles
{
	class SUG_Forester;
	class SUG_Forester_RHD: SUG_Forester
	{
		scope=2;
		displayName="$STR_SUG_Forester_RHD_Name";
		descriptionShort="$STR_SUG_Forester_RHD_Desc";
		model="\SUG_Forester_RHD\vehicles\forester_rhd.p3d";
	};
};
