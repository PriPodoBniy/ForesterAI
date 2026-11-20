// Subaru Forester SF5 Turbo - script class.
// Door / hood / trunk / seat logic follows vanilla CivilianSedan (4 doors, 4 seats), checked against
// scripts/4_world/entities/vehicles/inheritedcars/civiliansedan.c (BohemiaInteractive/DayZ-Script-Diff, master).
//
// Model facts this script depends on (forester.p3d, memory LOD): REAL size since the scale step (wheelbase 2.525 m, tyre
// radius 0.3537 m, roof 1.51 m; it was ~1.8x before), front is -Z,
// driver at +X (left-hand drive). Seat 0 driver (+X front), 1 co-driver (-X front), 2 cargo1 rear-left (+X),
// 3 cargo2 rear-right (-X). Engine memory points: ptcenginepos (0, 0.746, -1.374), dmgZone_engine (0, 0.719, -1.374).
//
// Where code runs: [S] server (and offline/singleplayer), [C] client only, [S+C] both (shared logic that must
// give the same answer on both sides, e.g. action / inventory conditions).

class SUG_Forester : CarScript
{
	protected ref UniversalTemperatureSource m_UTSource;
	protected ref UniversalTemperatureSourceSettings m_UTSSettings;
	protected ref UniversalTemperatureSourceLambdaEngine m_UTSLEngine;

	// [S+C] fuel-filler action component name resolved once (see GetActionCompNameFuel)
	protected string m_SUGFuelCompName;

	// [S+C] constructor
	void SUG_Forester()
	{
		m_EngineStartOK 		= "CivilianSedan_engine_start_SoundSet";
		m_EngineStartBattery	= "CivilianSedan_engine_failed_start_battery_SoundSet";
		m_EngineStartPlug		= "CivilianSedan_engine_failed_start_sparkplugs_SoundSet";
		m_EngineStartFuel		= "CivilianSedan_engine_failed_start_fuel_SoundSet";
		m_EngineStop 			= "CivilianSedan_engine_stop_SoundSet";
		m_EngineStopFuel		= "CivilianSedan_engine_stop_fuel_SoundSet";

		m_CarDoorOpenSound		= "offroad_door_open_SoundSet";
		m_CarDoorCloseSound		= "offroad_door_close_SoundSet";

		m_LightsComponent.RegisterLight("Front", new VehicleLightData(new CivilianSedanLightProfileFront()));
		m_LightsComponent.RegisterLight("Rear", new VehicleLightData(new CivilianSedanLightProfileRear()));

		m_HornComponent.RegisterSound(VehicleHornMode.SHORT, 	"CivilianSedan_Horn_Short_SoundSet");
		m_HornComponent.RegisterSound(VehicleHornMode.LONG, 	"CivilianSedan_Horn_SoundSet");

		// Engine position in model space (Car.SetEnginePos, proto native, 3_game/vehicles/car.c).
		// Script use: CarScript.HandleEngineSound() places the engine start / stop / failed-start sounds at
		// GetEnginePos() ([C], inside #ifndef SERVER). Other native uses are not documented.
		// Value = memory point ptcenginepos of forester.p3d (engine bay centre). SIGN: the engine reports memory points with x and z
		// negated relative to the p3d (test run 1: game z = -p3d z; front wheels, lights, vanilla Niva/Sedan all at +Z in game),
		// so the p3d value (0, 0.746, -1.374) is "0 0.75 1.37" here (real-size model; was "0 1.29 2.46" on the 1.8x model,
		// and -2.46 = rear of the car before test run 1).
		// Was "0 1.0 -1.2" (behind the hood hinge, z=-1.30, i.e. at the dashboard).
		// Vanilla for comparison: CivilianSedan "0 0.7 1.6", OffroadHatchback "0 0.7 1.2", Sedan_02 "0 0.7 -1.7".
		SetEnginePos("0 0.75 1.37");

		//! DEPRECATED (still declared in CarScript, kept like vanilla CivilianSedan)
		m_CarHornShortSoundName = "CivilianSedan_Horn_Short_SoundSet";
		m_CarHornLongSoundName	= "CivilianSedan_Horn_SoundSet";
	}

	void ~SUG_Forester()
	{
		m_UTSource = null;
		m_UTSSettings = null;
		m_UTSLEngine = null;
	}

	// [S+C] called on both; the heater (temperature source) is created on server / offline only
	override void EEInit()
	{
		super.EEInit();

		if (g_Game.IsServer() || !g_Game.IsMultiplayer())
		{
			m_UTSSettings 						= new UniversalTemperatureSourceSettings();
			m_UTSSettings.m_ManualUpdate 		= true;
			m_UTSSettings.m_TemperatureItemCap 	= GameConstants.ITEM_TEMPERATURE_NEUTRAL_ZONE_MIDDLE;
			m_UTSSettings.m_TemperatureCap		= 0;
			m_UTSSettings.m_RangeFull			= 0.5;
			m_UTSSettings.m_RangeMax			= 2;

			m_UTSLEngine						= new UniversalTemperatureSourceLambdaEngine();
			m_UTSource							= new UniversalTemperatureSource(this, m_UTSSettings, m_UTSLEngine);
		}

		#ifdef DIAG_DEVELOPER
		// Diagnostics for the owner's DayZDiag test run (scripts/run_cycle.ps1 greps SUGTEST lines).
		// Only compiled in diag builds; does nothing in retail.
		Print("SUGTEST: gameplay enginePos " + GetEnginePos() + " gears " + GetGearCount() + " redline " + EngineGetRPMRedline());
		Print("SUGTEST: gameplay refill memPoint " + MemoryPointExists("refill") + " pos_fuel " + MemoryPointExists("pos_fuel") + " fuelComp '" + GetActionCompNameFuel() + "' fuelDist " + GetActionDistanceFuel() + " oilDist " + GetActionDistanceOil() + " coolantDist " + GetActionDistanceCoolant());
		#endif
	}

	// [S+C]
	override bool NeedElectricitySourceDevice()
	{
		return true;
	}

	// [S+C]
	override EntityAI GetElectricitySourceDevice()
	{
		super.GetElectricitySourceDevice();

		return GetInventory().FindAttachment(CarBattery.SLOT_ID);
	}

	// [S+C]
	override string GetElectricitySourceDeviceType()
	{
		return "CarBattery";
	}

	// [S+C] engine callbacks; heater part is server / offline only
	override void OnEngineStart()
	{
		super.OnEngineStart();

		if (g_Game.IsServer() || !g_Game.IsMultiplayer())
		{
			if (m_UTSource)
				m_UTSource.SetDefferedActive(true, 20.0);
		}
	}

	override void OnEngineStop()
	{
		super.OnEngineStop();

		if (g_Game.IsServer() || !g_Game.IsMultiplayer())
		{
			if (m_UTSource)
				m_UTSource.SetDefferedActive(false, 10.0);
		}
	}

	// [S] body runs on server / offline only.
	// NOTE: like vanilla CivilianSedan / OffroadHatchback / Sedan_02 / Hatchback_02 / Offroad_02 / Truck_01 / Van_01,
	// this override does NOT call super.EOnPostSimulate. All vanilla cars do the same, so it is kept identical;
	// IEntity declares EOnPostSimulate as an 'event' method (1_core/proto/enentity.c) and the engine-side dispatch
	// semantics are not documented. Do not add super here without testing (risk of running CarScript logic twice).
	override void EOnPostSimulate(IEntity other, float timeSlice)
	{
		if (g_Game.IsServer() || !g_Game.IsMultiplayer())
		{
			if (m_UTSource && m_UTSource.IsActive())
			{
				m_UTSource.Update(m_UTSSettings, m_UTSLEngine);
			}
		}
	}

	// [S+C] player animation set inside the vehicle
	override int GetAnimInstance()
	{
		return VehicleAnimInstances.SEDAN;
	}

	// [C] 3rd person vehicle camera (DayZPlayerCamera3rdPersonVehicle): orbit distance around
	// vehicle origin + GetTransportCameraOffset(). Vanilla sedan 4.5 m / offset 1.3 m for a ~1.45 m tall car: used as is
	// since the model is real size (roof 1.51 m, length 4.38 m); it was 8.1 m / 2.34 m (x1.8) for the 1.8x model.
	// Was 5.5 m with the default offset "0 1.3 0" (pivot at mid-body height, view blocked by the tailgate).
	override float GetTransportCameraDistance()
	{
		return 4.5;
	}

	// [C]
	override vector GetTransportCameraOffset()
	{
		return "0 1.3 0";
	}

	// [S+C]
	override int GetSeatAnimationType(int posIdx)
	{
		switch (posIdx)
		{
		case 0:
			return DayZPlayerConstants.VEHICLESEAT_DRIVER;
		case 1:
			return DayZPlayerConstants.VEHICLESEAT_CODRIVER;
		case 2:
			return DayZPlayerConstants.VEHICLESEAT_PASSENGER_L;
		case 3:
			return DayZPlayerConstants.VEHICLESEAT_PASSENGER_R;
		}

		return 0;
	}

	// [S+C] inventory condition (UI on client, validated on server)
	override bool CanReleaseAttachment(EntityAI attachment)
	{
		if (!super.CanReleaseAttachment(attachment))
			return false;

		string attType = attachment.GetType();

		if (EngineIsOn() || GetCarDoorsState("SUGForester_Hood") == CarDoorState.DOORS_CLOSED)
		{
			if (attType == "CarRadiator" || attType == "CarBattery" || attType == "SparkPlug")
				return false;
		}

		return true;
	}

	// No CanManipulateSpareWheel override (vanilla sedan has one): this car has no spare wheel slot.

	// [S+C] inventory UI condition
	override bool CanDisplayAttachmentCategory(string category_name)
	{
		if (!super.CanDisplayAttachmentCategory(category_name))
			return false;

		category_name.ToLower();
		if (category_name.Contains("engine"))
		{
			if (GetCarDoorsState("SUGForester_Hood") == CarDoorState.DOORS_CLOSED)
				return false;
		}

		return true;
	}

	// [S+C]
	override bool CanDisplayCargo()
	{
		if (!super.CanDisplayCargo())
			return false;

		if (GetCarDoorsState("SUGForester_Trunk") == CarDoorState.DOORS_CLOSED)
			return false;

		return true;
	}

	// [S+C]
	override int GetCarDoorsState(string slotType)
	{
		CarDoor carDoor;

		Class.CastTo(carDoor, FindAttachmentBySlotName(slotType));
		if (!carDoor)
		{
			return CarDoorState.DOORS_MISSING;
		}

		switch (slotType)
		{
		case "SUGForester_DriverDoors":
			return TranslateAnimationPhaseToCarDoorState("DoorsDriver");

		case "SUGForester_CoDriverDoors":
			return TranslateAnimationPhaseToCarDoorState("DoorsCoDriver");

		case "SUGForester_Cargo1Doors":
			return TranslateAnimationPhaseToCarDoorState("DoorsCargo1");

		case "SUGForester_Cargo2Doors":
			return TranslateAnimationPhaseToCarDoorState("DoorsCargo2");

		case "SUGForester_Trunk":
			return TranslateAnimationPhaseToCarDoorState("DoorsTrunk");

		case "SUGForester_Hood":
			return TranslateAnimationPhaseToCarDoorState("DoorsHood");
		}

		return CarDoorState.DOORS_MISSING;
	}

	// [S+C] get in / get out condition
	override bool CrewCanGetThrough(int posIdx)
	{
		switch (posIdx)
		{
		case 0:
			if (GetCarDoorsState("SUGForester_DriverDoors") == CarDoorState.DOORS_CLOSED)
				return false;
			return true;

		case 1:
			if (GetCarDoorsState("SUGForester_CoDriverDoors") == CarDoorState.DOORS_CLOSED)
				return false;
			return true;

		case 2:
			if (GetCarDoorsState("SUGForester_Cargo1Doors") == CarDoorState.DOORS_CLOSED)
				return false;
			return true;

		case 3:
			if (GetCarDoorsState("SUGForester_Cargo2Doors") == CarDoorState.DOORS_CLOSED)
				return false;
			return true;
		}

		return false;
	}

	// [S+C]
	override string GetDoorSelectionNameFromSeatPos(int posIdx)
	{
		switch (posIdx)
		{
		case 0:
			return "doors_driver";
		case 1:
			return "doors_codriver";
		case 2:
			return "doors_cargo1";
		case 3:
			return "doors_cargo2";
		}

		return super.GetDoorSelectionNameFromSeatPos(posIdx);
	}

	// [S+C]
	override string GetDoorInvSlotNameFromSeatPos(int posIdx)
	{
		switch (posIdx)
		{
		case 0:
			return "SUGForester_DriverDoors";
		case 1:
			return "SUGForester_CoDriverDoors";
		case 2:
			return "SUGForester_Cargo1Doors";
		case 3:
			return "SUGForester_Cargo2Doors";
		}

		return super.GetDoorInvSlotNameFromSeatPos(posIdx);
	}

	// [C] sound controllers
	// 0 full ambient and engine sound
	// 1 zero ambient and engine sound
	override float OnSound(CarSoundCtrl ctrl, float oldValue)
	{
		switch (ctrl)
		{
		case CarSoundCtrl.DOORS:
			float newValue = 0;
			if (GetCarDoorsState("SUGForester_DriverDoors") == CarDoorState.DOORS_CLOSED)
				newValue += 0.25;

			if (GetCarDoorsState("SUGForester_CoDriverDoors") == CarDoorState.DOORS_CLOSED)
				newValue += 0.25;

			if (GetCarDoorsState("SUGForester_Cargo1Doors") == CarDoorState.DOORS_CLOSED)
				newValue += 0.25;

			if (GetCarDoorsState("SUGForester_Cargo2Doors") == CarDoorState.DOORS_CLOSED)
				newValue += 0.25;

			if (GetHealthLevel("WindowFront") == GameConstants.STATE_RUINED)
				newValue -= 0.6;

			if (GetHealthLevel("WindowBack") == GameConstants.STATE_RUINED)
				newValue -= 0.6;

			return Math.Clamp(newValue, 0, 1);
		}

		return super.OnSound(ctrl, oldValue);
	}

	// [S+C]
	override string GetAnimSourceFromSelection(string selection)
	{
		switch (selection)
		{
		case "doors_driver":
			return "DoorsDriver";
		case "doors_codriver":
			return "DoorsCoDriver";
		case "doors_cargo1":
			return "DoorsCargo1";
		case "doors_cargo2":
			return "DoorsCargo2";
		case "doors_hood":
			return "DoorsHood";
		case "doors_trunk":
			return "DoorsTrunk";
		}

		return "";
	}

	// [S+C]
	override bool IsVitalGlowPlug()
	{
		return false;
	}

	// [S+C]
	override bool CanReachSeatFromSeat(int currentSeat, int nextSeat)
	{
		switch (currentSeat)
		{
		case 0:
			return nextSeat == 1;

		case 1:
			return nextSeat == 0;

		case 2:
			return nextSeat == 3;

		case 3:
			return nextSeat == 2;
		}

		return false;
	}

	// [S+C]
	override bool CanReachDoorsFromSeat(string pDoorsSelection, int pCurrentSeat)
	{
		switch (pCurrentSeat)
		{
		case 0:
			return pDoorsSelection == "DoorsDriver";

		case 1:
			return pDoorsSelection == "DoorsCoDriver";

		case 2:
			return pDoorsSelection == "DoorsCargo1";

		case 3:
			return pDoorsSelection == "DoorsCargo2";
		}

		return false;
	}

	// ---- refuelling / coolant (action conditions, [S+C]) -------------------------------------------------------
	// Vanilla Transport reads the fuel filler from memory point "refill" (Transport constructor) and ActionFillFuel
	// requires the aimed component to carry a selection named GetActionCompNameFuel() ("refill") within
	// GetActionDistanceFuel() (1.5 m) of that point. forester.p3d has neither a "refill" memory point nor a "refill"
	// selection (its filler point is called "pos_fuel", which no vanilla script reads), so refuelling was impossible.
	// Fallback until the model gets a proper "refill" point + selection: use pos_fuel and the right-rear fender
	// component (dmgZone_fender_2_2, which contains pos_fuel). As soon as a "refill" memory point exists the
	// vanilla behaviour is used again.

	override vector GetRefillPointPosWS()
	{
		if (!MemoryPointExists("refill") && MemoryPointExists("pos_fuel"))
			return ModelToWorld(GetMemoryPointPos("pos_fuel"));

		return super.GetRefillPointPosWS();
	}

	override string GetActionCompNameFuel()
	{
		if (MemoryPointExists("refill"))
			return super.GetActionCompNameFuel();

		if (m_SUGFuelCompName == "")
		{
			// selection names in the binarized model may be lower-cased: take the exact spelling the model reports
			// TODO verify in game: which spelling GetActionComponentNameList returns (SUGTEST fuelComp line)
			m_SUGFuelCompName = "dmgzone_fender_2_2";
			TStringArray selections = new TStringArray();
			GetSelectionList(selections);
			string lowered;
			foreach (string selection : selections)
			{
				lowered = selection;
				lowered.ToLower();
				if (lowered == "dmgzone_fender_2_2")
				{
					m_SUGFuelCompName = selection;
					break;
				}
			}
		}

		return m_SUGFuelCompName;
	}

	// Vanilla 1.5 m (Transport, transport.c:467) / 2.0 m (CarScript coolant) are measured from the memory point to the player's
	// feet. Real-size model: pos_fuel 0.93 m above ground, ptcCoolantPos 0.80 m -> the vanilla values again (they were x1.8 =
	// 2.7 / 3.6 for the 1.8x model). BUT ActionFillBrakes also reads GetActionDistanceFuel() as the distance to the CAR ORIGIN
	// (actionfillbrakes.c:45-48), which at the open hood is 2.8 .. 3.1 m (see the block below) -> 3.2 m (points audit 7.1, [S+C]).
	override float GetActionDistanceFuel()
	{
		return 3.2;
	}

	override float GetActionDistanceCoolant()
	{
		return 2.0;
	}

	// ---- fluids at the open hood (points audit 7.1, [S+C]; distances measured in the REAL-SIZE model, metres) -------
	// Model: front bumper at z -2.09, refill point (-0.79; 0.93; +1.50), ptcCoolantPos (0; 0.80; -1.54), radiator/engine box at
	// z -1.85 / -1.65..-0.87. The player stands at the open hood: in front of the bumper (0.7 .. 1.0 m ahead) or beside the engine bay.
	//  - coolant: ActionFillCoolant (4_world/.../vehicles/actionfillcoolant.c:80-82) measures from ptcCoolantPos: 1.3 .. 1.75 m
	//    in those spots -> vanilla CarScript.GetActionDistanceCoolant() = 2.0 (carscript.c:2265) is enough, kept above.
	//  - oil: ActionFillOil (actionfilloil.c:55-57) measures from GetRefillPointPosWS() = the fuel filler at the REAR right
	//    fender, to the player: 3.4 .. 4.75 m in those spots -> vanilla 2.0 (carscript.c:2275) is far too small. 5.0 covers them;
	//    it is not a hole for fuel: refuelling is a separate action that also needs the cursor on the "refill" component.
	//  - brake fluid: ActionFillBrakes (actionfillbrakes.c:45-48) measures from the CAR ORIGIN (ground under the middle of the
	//    wheelbase) to the player with GetActionDistanceFuel() (not GetActionDistanceBrakes(), carscript.c:2285, which that
	//    action never reads): 2.8 m (0.7 m ahead of the bumper) .. 3.1 m (1.0 m ahead). The vanilla 1.5 m (actionfillfuel.c:60-62 uses
	//    the same getter for the filler) is too small for that, so the shared getter is raised to 3.2 above.
	//    Fuel is only loosened from 1.5 to 3.2 m around the filler; it still needs the cursor on the "refill" component.
	override float GetActionDistanceOil()
	{
		return 5.0;
	}

	// [S] creates entities (debug spawn / test mission)
	override void OnDebugSpawn()
	{
		SpawnUniversalParts();
		SpawnAdditionalItems();
		FillUpCarFluids();

		GameInventory inventory = GetInventory();
		inventory.CreateInInventory("SUG_Forester_Wheel");
		inventory.CreateInInventory("SUG_Forester_Wheel");
		inventory.CreateInInventory("SUG_Forester_Wheel");
		inventory.CreateInInventory("SUG_Forester_Wheel");

		inventory.CreateInInventory("SUG_Forester_Door_1_1");
		inventory.CreateInInventory("SUG_Forester_Door_2_1");
		inventory.CreateInInventory("SUG_Forester_Door_1_2");
		inventory.CreateInInventory("SUG_Forester_Door_2_2");
		inventory.CreateInInventory("SUG_Forester_Hood");
		inventory.CreateInInventory("SUG_Forester_Trunk");

		//-----IN CAR CARGO
		inventory.CreateInInventory("SUG_Forester_Wheel");
	}

	// [S+C] push action
	override float GetPushForceCoefficientMultiplier()
	{
		return 1.5;
	}
}
