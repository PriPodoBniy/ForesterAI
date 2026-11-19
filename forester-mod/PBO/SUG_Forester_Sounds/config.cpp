// SUG_Forester_Sounds - separate addon PBO (prefix SUG_Forester_Sounds), Stage A.
// Gives SUG_Forester the running-engine, tyre, surface and rain loops by REUSING VANILLA
// CivilianSedan (Olga 24) soundsets. No .ogg files of our own are referenced here.
//
// Why a patch is needed: SUG_Forester inherits CarScript, not CivilianSedan. Vanilla CivilianSedan's
// class Sounds is not in the CivilianSedan block of P:\DZ\vehicles\wheeled\config.cpp (build_config.py copies
// that block verbatim and the result has no Sounds), it is patched in by the sound addon DZ_Sounds_Effects.
// A CarScript child therefore gets no engine/tyre loops. Details + sources: docs/reports/sounds.md.
//
// Every soundset name below is listed with its evidence in scripts/sound-tools/vanilla_soundsets.txt.
// Names seen in only one public source are commented out: // TODO verify against P:\DZ\sounds\...
// (scripts/sound-tools/verify_vanilla_soundsets.ps1 greps them on the P: drive).
// Stage B (own Subaru recordings) is prepared in stageB_draft.hpp.txt and is NOT part of this config.

class CfgPatches
{
	class SUG_Forester_Sounds
	{
		units[]={};
		weapons[]={};
		requiredVersion=0.1;
		// SUG_Forester: our class must exist before it is patched.
		// DZ_Sounds_Effects: defines the vanilla vehicle CfgSoundSets used below (DZ\sounds\hpp\config.cpp).
		requiredAddons[]={"SUG_Forester","DZ_Sounds_Effects"};
	};
};

class CfgVehicles
{
	class CarScript;
	class SUG_Forester: CarScript
	{
		class Sounds
		{
			// Same values as vanilla-derived sedan/offroad Sounds blocks in public mods (see report).
			thrust=0.6;
			thrustTurbo=1;
			thrustGentle=0.3;
			thrustSmoothCoef=0.02;
			camposSmoothCoef=0.03;
			// exterior loops (filtered when the camera is inside the car)
			soundSetsFilter[]=
			{
				"CivilianSedan_Engine_Ext_Rpm0_SoundSet",
				"CivilianSedan_Engine_Ext_Rpm1_SoundSet",
				"CivilianSedan_Engine_Ext_Rpm2_SoundSet",
				"CivilianSedan_Engine_Ext_Rpm3_SoundSet",
				"CivilianSedan_Engine_Ext_Rpm4_SoundSet",
				"CivilianSedan_Engine_Ext_Rpm5_SoundSet",
				"CivilianSedan_Engine_Offload_Ext_Rpm1_SoundSet",
				"CivilianSedan_Engine_Offload_Ext_Rpm2_SoundSet",
				"CivilianSedan_Engine_Offload_Ext_Rpm3_SoundSet",
				"CivilianSedan_Engine_Offload_Ext_Rpm4_SoundSet",
				"CivilianSedan_Engine_Offload_Ext_Rpm5_SoundSet",
				"CivilianSedan_Engine_Ext_Broken_SoundSet",
				"CivilianSedan_Tires_rock_slow_EXT_SoundSet",
				"CivilianSedan_Tires_rock_fast_EXT_SoundSet",
				"CivilianSedan_Tires_grass_slow_EXT_SoundSet",
				"CivilianSedan_Tires_grass_fast_EXT_SoundSet",
				"CivilianSedan_Tires_gravel_slow_EXT_SoundSet",
				"CivilianSedan_Tires_gravel_fast_EXT_SoundSet",
				"CivilianSedan_Tires_gravel_dust_fast_EXT_SoundSet",
				"CivilianSedan_Tires_asphalt_slow_EXT_SoundSet",
				"CivilianSedan_Tires_asphalt_fast_EXT_SoundSet",
				"CivilianSedan_Tires_water_slow_EXT_SoundSet",
				"CivilianSedan_Tires_water_fast_EXT_SoundSet",
				// TODO verify against P:\DZ\sounds\... (one public source each; newer game versions, snow/ice):
				// "CivilianSedan_Tires_ice_slow_Ext_SoundSet",
				// "CivilianSedan_Tires_ice_fast_Ext_SoundSet",
				// "CivilianSedan_Tires_snow_slow_Ext_SoundSet",
				// "CivilianSedan_Tires_snow_fast_Ext_SoundSet",
				// TODO verify against P:\DZ\sounds\... (one public source):
				// "CivilianSedan_damper_left_SoundSet",
				// "CivilianSedan_damper_right_SoundSet",
				"CivilianSedan_skid_dirt_SoundSet",
				"CivilianSedan_dirt_turn_SoundSet",
				"CivilianSedan_Rain_Ext_SoundSet"
			};
			// interior loops (camera inside)
			soundSetsInt[]=
			{
				"CivilianSedan_Tires_asphalt_fast_general_INT_SoundSet"
				// TODO verify against P:\DZ\sounds\... (one public source), then add with a comma above:
				// "CivilianSedan_Wind_SoundSet"
			};
		};
	};
};
