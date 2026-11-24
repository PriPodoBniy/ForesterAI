// Черновик Stage B для отдельного прослушивания и проверки.
// При штатной сборке Forester используется config.cpp из PBO/SUG_Forester_Sounds.
// Обороты записей: 900, 1800, 2800, 3900, 5100, 6300.
// Для Offload Rpm5 оставлен ванильный SoundSet, своей записи на этих оборотах пока нет.
// Контроллеры звука, кривые и переходы требуют прогона в DayZ.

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

class CfgSoundShaders
{
	class SUG_Forester_Engine_Base_SoundShader
	{
		range=120; // TODO tune (vanilla car engines are audible roughly 80-150 m; not verified)
	};
	// ---- load (on throttle) ----
	class SUG_Forester_Engine_Ext_Rpm0_SoundShader: SUG_Forester_Engine_Base_SoundShader
	{
		samples[]={{"SUG_Forester_Sounds\sounds\engine\sug_forester_engine_rpm0",1}};
		frequency="rpm / 900";
		volume="engineOn * 0.8 * (1 - (rpm factor [1200,1700])) * ((1 - 0.3*doors) max campos)";
	};
	class SUG_Forester_Engine_Ext_Rpm1_SoundShader: SUG_Forester_Engine_Base_SoundShader
	{
		samples[]={{"SUG_Forester_Sounds\sounds\engine\sug_forester_engine_rpm1",1}};
		frequency="rpm / 1800";
		volume="engineOn * 0.85 * (rpm factor [1200,1700]) * (1 - (rpm factor [2100,2700])) * (thrust factor [0.1,0.4]) * ((1 - 0.3*doors) max campos)";
	};
	class SUG_Forester_Engine_Ext_Rpm2_SoundShader: SUG_Forester_Engine_Base_SoundShader
	{
		samples[]={{"SUG_Forester_Sounds\sounds\engine\sug_forester_engine_rpm2",1}};
		frequency="rpm / 2800";
		volume="engineOn * 0.9 * (rpm factor [2100,2700]) * (1 - (rpm factor [3100,3800])) * (thrust factor [0.1,0.4]) * ((1 - 0.3*doors) max campos)";
	};
	class SUG_Forester_Engine_Ext_Rpm3_SoundShader: SUG_Forester_Engine_Base_SoundShader
	{
		samples[]={{"SUG_Forester_Sounds\sounds\engine\sug_forester_engine_rpm3",1}};
		frequency="rpm / 3900";
		volume="engineOn * 0.95 * (rpm factor [3100,3800]) * (1 - (rpm factor [4300,5000])) * (thrust factor [0.1,0.4]) * ((1 - 0.3*doors) max campos)";
	};
	class SUG_Forester_Engine_Ext_Rpm4_SoundShader: SUG_Forester_Engine_Base_SoundShader
	{
		samples[]={{"SUG_Forester_Sounds\sounds\engine\sug_forester_engine_rpm4",1}};
		frequency="rpm / 5100";
		volume="engineOn * 1.0 * (rpm factor [4300,5000]) * (1 - (rpm factor [5500,6200])) * (thrust factor [0.1,0.4]) * ((1 - 0.3*doors) max campos)";
	};
	class SUG_Forester_Engine_Ext_Rpm5_SoundShader: SUG_Forester_Engine_Base_SoundShader
	{
		samples[]={{"SUG_Forester_Sounds\sounds\engine\sug_forester_engine_rpm5",1}};
		frequency="rpm / 6300";
		volume="engineOn * 1.0 * (rpm factor [5500,6200]) * (thrust factor [0.1,0.4]) * ((1 - 0.3*doors) max campos)";
	};
	// ---- offload (throttle closed, engine braking) ----
	class SUG_Forester_Engine_Offload_Ext_Rpm1_SoundShader: SUG_Forester_Engine_Base_SoundShader
	{
		samples[]={{"SUG_Forester_Sounds\sounds\engine\sug_forester_engine_offload_rpm1",1}};
		frequency="rpm / 1800";
		volume="engineOn * 0.7 * (rpm factor [1200,1700]) * (1 - (rpm factor [2100,2700])) * (1 - (thrust factor [0.1,0.4])) * ((1 - 0.3*doors) max campos)";
	};
	class SUG_Forester_Engine_Offload_Ext_Rpm2_SoundShader: SUG_Forester_Engine_Base_SoundShader
	{
		samples[]={{"SUG_Forester_Sounds\sounds\engine\sug_forester_engine_offload_rpm2",1}};
		frequency="rpm / 2800";
		volume="engineOn * 0.7 * (rpm factor [2100,2700]) * (1 - (rpm factor [3100,3800])) * (1 - (thrust factor [0.1,0.4])) * ((1 - 0.3*doors) max campos)";
	};
	class SUG_Forester_Engine_Offload_Ext_Rpm3_SoundShader: SUG_Forester_Engine_Base_SoundShader
	{
		samples[]={{"SUG_Forester_Sounds\sounds\engine\sug_forester_engine_offload_rpm3",1}};
		frequency="rpm / 3900";
		volume="engineOn * 0.75 * (rpm factor [3100,3800]) * (1 - (rpm factor [4300,5000])) * (1 - (thrust factor [0.1,0.4])) * ((1 - 0.3*doors) max campos)";
	};
	class SUG_Forester_Engine_Offload_Ext_Rpm4_SoundShader: SUG_Forester_Engine_Base_SoundShader
	{
		samples[]={{"SUG_Forester_Sounds\sounds\engine\sug_forester_engine_offload_rpm4",1}};
		frequency="rpm / 5100";
		volume="engineOn * 0.8 * (rpm factor [4300,5000]) * (1 - (rpm factor [5500,6200])) * (1 - (thrust factor [0.1,0.4])) * ((1 - 0.3*doors) max campos)";
	};
	// ---- turbo spool: extra loop layer, only with real throttle above ~2800 rpm ----
	class SUG_Forester_Turbo_Spool_SoundShader: SUG_Forester_Engine_Base_SoundShader
	{
		samples[]={{"SUG_Forester_Sounds\sounds\engine\sug_forester_turbo_spool",1}};
		frequency="0.85 + 0.35 * (rpm factor [2800,6500])";
		volume="engineOn * 0.45 * (rpm factor [2800,4000]) * (thrust factor [0.5,0.9]) * ((1 - 0.3*doors) max campos)";
	};
	// ---- one-shots (played from script, see docs/sounds-plan.md) ----
	class SUG_Forester_OneShot_Base_SoundShader
	{
		range=60; // TODO tune
		volume=1;
	};
	class SUG_Forester_Engine_Start_SoundShader: SUG_Forester_OneShot_Base_SoundShader
	{
		samples[]={{"SUG_Forester_Sounds\sounds\engine\sug_forester_engine_start",1}};
	};
	class SUG_Forester_Engine_Stop_SoundShader: SUG_Forester_OneShot_Base_SoundShader
	{
		samples[]={{"SUG_Forester_Sounds\sounds\engine\sug_forester_engine_stop",1}};
	};
	class SUG_Forester_Turbo_BOV_SoundShader: SUG_Forester_OneShot_Base_SoundShader
	{
		samples[]={{"SUG_Forester_Sounds\sounds\engine\sug_forester_turbo_bov",1}};
	};
	class SUG_Forester_Door_Open_SoundShader: SUG_Forester_OneShot_Base_SoundShader
	{
		range=30;
		samples[]={{"SUG_Forester_Sounds\sounds\body\sug_forester_door_open",1}};
	};
	class SUG_Forester_Door_Close_SoundShader: SUG_Forester_OneShot_Base_SoundShader
	{
		range=30;
		samples[]={{"SUG_Forester_Sounds\sounds\body\sug_forester_door_close",1}};
	};
	class SUG_Forester_Hood_Close_SoundShader: SUG_Forester_OneShot_Base_SoundShader
	{
		range=30;
		samples[]={{"SUG_Forester_Sounds\sounds\body\sug_forester_hood_close",1}};
	};
	class SUG_Forester_Trunk_Open_SoundShader: SUG_Forester_OneShot_Base_SoundShader
	{
		range=30;
		samples[]={{"SUG_Forester_Sounds\sounds\body\sug_forester_trunk_open",1}};
	};
	class SUG_Forester_Trunk_Close_SoundShader: SUG_Forester_OneShot_Base_SoundShader
	{
		range=30;
		samples[]={{"SUG_Forester_Sounds\sounds\body\sug_forester_trunk_close",1}};
	};
	class SUG_Forester_Horn_SoundShader: SUG_Forester_OneShot_Base_SoundShader
	{
		range=200;
		samples[]={{"SUG_Forester_Sounds\sounds\body\sug_forester_horn_loop",1}};
	};
	class SUG_Forester_Horn_Short_SoundShader: SUG_Forester_OneShot_Base_SoundShader
	{
		range=200;
		samples[]={{"SUG_Forester_Sounds\sounds\body\sug_forester_horn_short",1}};
	};
};

class CfgSoundSets
{
	// vanilla bases (exist in DZ_Sounds_Effects, see scripts/sound-tools/vanilla_soundsets.txt). Inheriting keeps
	// vanilla 3D processing / attenuation / loop flags, so we do not have to guess those parameter names.
	class baseEngineCivilianSedan_EXT_SoundSet;
	class baseVehiclesCivilianSedan_SoundSet;

	class SUG_Forester_Engine_Ext_Rpm0_SoundSet: baseEngineCivilianSedan_EXT_SoundSet { soundShaders[]={"SUG_Forester_Engine_Ext_Rpm0_SoundShader"}; };
	class SUG_Forester_Engine_Ext_Rpm1_SoundSet: baseEngineCivilianSedan_EXT_SoundSet { soundShaders[]={"SUG_Forester_Engine_Ext_Rpm1_SoundShader"}; };
	class SUG_Forester_Engine_Ext_Rpm2_SoundSet: baseEngineCivilianSedan_EXT_SoundSet { soundShaders[]={"SUG_Forester_Engine_Ext_Rpm2_SoundShader"}; };
	class SUG_Forester_Engine_Ext_Rpm3_SoundSet: baseEngineCivilianSedan_EXT_SoundSet { soundShaders[]={"SUG_Forester_Engine_Ext_Rpm3_SoundShader"}; };
	class SUG_Forester_Engine_Ext_Rpm4_SoundSet: baseEngineCivilianSedan_EXT_SoundSet { soundShaders[]={"SUG_Forester_Engine_Ext_Rpm4_SoundShader"}; };
	class SUG_Forester_Engine_Ext_Rpm5_SoundSet: baseEngineCivilianSedan_EXT_SoundSet { soundShaders[]={"SUG_Forester_Engine_Ext_Rpm5_SoundShader"}; };
	class SUG_Forester_Engine_Offload_Ext_Rpm1_SoundSet: baseEngineCivilianSedan_EXT_SoundSet { soundShaders[]={"SUG_Forester_Engine_Offload_Ext_Rpm1_SoundShader"}; };
	class SUG_Forester_Engine_Offload_Ext_Rpm2_SoundSet: baseEngineCivilianSedan_EXT_SoundSet { soundShaders[]={"SUG_Forester_Engine_Offload_Ext_Rpm2_SoundShader"}; };
	class SUG_Forester_Engine_Offload_Ext_Rpm3_SoundSet: baseEngineCivilianSedan_EXT_SoundSet { soundShaders[]={"SUG_Forester_Engine_Offload_Ext_Rpm3_SoundShader"}; };
	class SUG_Forester_Engine_Offload_Ext_Rpm4_SoundSet: baseEngineCivilianSedan_EXT_SoundSet { soundShaders[]={"SUG_Forester_Engine_Offload_Ext_Rpm4_SoundShader"}; };
	class SUG_Forester_Turbo_Spool_SoundSet: baseEngineCivilianSedan_EXT_SoundSet { soundShaders[]={"SUG_Forester_Turbo_Spool_SoundShader"}; };

	// one-shots: same base as vanilla CivilianSedan_engine_start/stop_SoundSet
	class SUG_Forester_Engine_Start_SoundSet: baseVehiclesCivilianSedan_SoundSet { soundShaders[]={"SUG_Forester_Engine_Start_SoundShader"}; };
	class SUG_Forester_Engine_Stop_SoundSet: baseVehiclesCivilianSedan_SoundSet { soundShaders[]={"SUG_Forester_Engine_Stop_SoundShader"}; };
	class SUG_Forester_Turbo_BOV_SoundSet: baseVehiclesCivilianSedan_SoundSet { soundShaders[]={"SUG_Forester_Turbo_BOV_SoundShader"}; };
	class SUG_Forester_Door_Open_SoundSet: baseVehiclesCivilianSedan_SoundSet { soundShaders[]={"SUG_Forester_Door_Open_SoundShader"}; };
	class SUG_Forester_Door_Close_SoundSet: baseVehiclesCivilianSedan_SoundSet { soundShaders[]={"SUG_Forester_Door_Close_SoundShader"}; };
	class SUG_Forester_Hood_Close_SoundSet: baseVehiclesCivilianSedan_SoundSet { soundShaders[]={"SUG_Forester_Hood_Close_SoundShader"}; };
	class SUG_Forester_Trunk_Open_SoundSet: baseVehiclesCivilianSedan_SoundSet { soundShaders[]={"SUG_Forester_Trunk_Open_SoundShader"}; };
	class SUG_Forester_Trunk_Close_SoundSet: baseVehiclesCivilianSedan_SoundSet { soundShaders[]={"SUG_Forester_Trunk_Close_SoundShader"}; };
	// horn: the long horn must loop while the key is held. TODO verify against P:\DZ\sounds\... how vanilla
	// CivilianSedan_Horn_SoundSet sets loop / which base it uses, and copy that base here instead of loop=1.
	class SUG_Forester_Horn_SoundSet: baseVehiclesCivilianSedan_SoundSet { soundShaders[]={"SUG_Forester_Horn_SoundShader"}; loop=1; };
	class SUG_Forester_Horn_Short_SoundSet: baseVehiclesCivilianSedan_SoundSet { soundShaders[]={"SUG_Forester_Horn_Short_SoundShader"}; };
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
				"SUG_Forester_Engine_Ext_Rpm0_SoundSet",
				"SUG_Forester_Engine_Ext_Rpm1_SoundSet",
				"SUG_Forester_Engine_Ext_Rpm2_SoundSet",
				"SUG_Forester_Engine_Ext_Rpm3_SoundSet",
				"SUG_Forester_Engine_Ext_Rpm4_SoundSet",
				"SUG_Forester_Engine_Ext_Rpm5_SoundSet",
				"SUG_Forester_Engine_Offload_Ext_Rpm1_SoundSet",
				"SUG_Forester_Engine_Offload_Ext_Rpm2_SoundSet",
				"SUG_Forester_Engine_Offload_Ext_Rpm3_SoundSet",
				"SUG_Forester_Engine_Offload_Ext_Rpm4_SoundSet",
				"CivilianSedan_Engine_Offload_Ext_Rpm5_SoundSet",
				"SUG_Forester_Turbo_Spool_SoundSet",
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
