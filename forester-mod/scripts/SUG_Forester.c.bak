// Subaru Forester SF5 Turbo - script class.
// Door / hood / trunk / seat logic follows vanilla CivilianSedan (4 doors, 4 seats).

class SUG_Forester : CarScript
{
	protected ref UniversalTemperatureSource m_UTSource;
	protected ref UniversalTemperatureSourceSettings m_UTSSettings;
	protected ref UniversalTemperatureSourceLambdaEngine m_UTSLEngine;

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

		SetEnginePos("0 1.0 -1.2");

		//! DEPRECATED
		m_CarHornShortSoundName = "CivilianSedan_Horn_Short_SoundSet";
		m_CarHornLongSoundName	= "CivilianSedan_Horn_SoundSet";
	}

	void ~SUG_Forester()
	{
		m_UTSource = null;
		m_UTSSettings = null;
		m_UTSLEngine = null;
	}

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
	}

	override bool NeedElectricitySourceDevice()
	{
		return true;
	}

	override EntityAI GetElectricitySourceDevice()
	{
		super.GetElectricitySourceDevice();

		return GetInventory().FindAttachment(CarBattery.SLOT_ID);
	}

	override string GetElectricitySourceDeviceType()
	{
		return "CarBattery";
	}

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

	override int GetAnimInstance()
	{
		return VehicleAnimInstances.SEDAN;
	}

	override float GetTransportCameraDistance()
	{
		return 5.5;
	}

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

	override bool CanDisplayCargo()
	{
		if (!super.CanDisplayCargo())
			return false;

		if (GetCarDoorsState("SUGForester_Trunk") == CarDoorState.DOORS_CLOSED)
			return false;

		return true;
	}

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

	override bool IsVitalGlowPlug()
	{
		return false;
	}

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

	override float GetPushForceCoefficientMultiplier()
	{
		return 1.5;
	}
}
