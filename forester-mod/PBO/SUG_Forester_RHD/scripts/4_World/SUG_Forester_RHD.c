// Subaru Forester SF5, right-hand drive (SUG_Forester_RHD.pbo, shipped inside @SUG_Forester, needs SUG_Forester.pbo + SUG_Forester_Sounds.pbo).
//
// forester_rhd.p3d keeps every selection / memory point NAME of forester.p3d; only positions changed:
//   seat 0 = driver    : pos_driver, crewDriver, seat_driver on the car's RIGHT (-X), steering wheel and cluster there too
//   seat 1 = co-driver : pos_codriver, crewCoDriver, seat_codriver on the car's LEFT (+X)
//   seats 2/3 (rear)   : unchanged (cargo1 left, cargo2 right)
// The doors are physical parts and keep their names and sides:
//   LEFT  front door  = slot SUGForester_DriverDoors,   selection doors_driver,   anim source DoorsDriver
//   RIGHT front door  = slot SUGForester_CoDriverDoors, selection doors_codriver, anim source DoorsCoDriver
// So the only thing to change is which front door belongs to which front seat: seat 0 uses the RIGHT door, seat 1 the
// LEFT one. Everything else (door state, anim sources, damage, sounds, fuel, camera, OnDebugSpawn) is inherited.
//
// Vanilla methods overridden here, signatures checked against BohemiaInteractive/DayZ-Script-Diff (master):
//   bool   Transport.CrewCanGetThrough(int posIdx)                         3_game/vehicles/transport.c
//   bool   Transport.CanReachDoorsFromSeat(string pDoorsSelection, int pCurrentSeat)
//   int    Transport.GetSeatIndexFromDoor(string pDoorSelection)            (default: DoorsDriver -> 0, DoorsCoDriver -> 1)
//   string CarScript.GetDoorSelectionNameFromSeatPos(int posIdx)           4_world/entities/vehicles/carscript.c
//   string CarScript.GetDoorInvSlotNameFromSeatPos(int posIdx)
// Not overridden, on purpose:
//   GetSeatAnimationType: seat 0 stays VEHICLESEAT_DRIVER (driving animations, hands on the wheel, engine/gear actions);
//     the seat type does not carry a side. Vanilla has no right-hand variant of the get-in / door animations.
//   CanReachSeatFromSeat (0<->1, 2<->3), OnSound DOORS (all four doors weigh the same), GetCarDoorsState,
//   GetAnimSourceFromSelection: by index or by door, not by side.
//
// Where code runs: [S+C] = both (action / inventory conditions must give the same answer on server and client).

class SUG_Forester_RHD extends SUG_Forester
{
	// [S+C] get in / get out / pull out: the front door on the seat's side must not be closed
	// (callers: ActionGetInTransport, ActionGetOutTransport, ActionPullBodyFromTransport)
	override bool CrewCanGetThrough(int posIdx)
	{
		switch (posIdx)
		{
		case 0:
			if (GetCarDoorsState("SUGForester_CoDriverDoors") == CarDoorState.DOORS_CLOSED)
				return false;
			return true;

		case 1:
			if (GetCarDoorsState("SUGForester_DriverDoors") == CarDoorState.DOORS_CLOSED)
				return false;
			return true;
		}

		return super.CrewCanGetThrough(posIdx);
	}

	// [S+C] door selection used by ActionCarDoors (open/close from inside)
	override string GetDoorSelectionNameFromSeatPos(int posIdx)
	{
		switch (posIdx)
		{
		case 0:
			return "doors_codriver";
		case 1:
			return "doors_driver";
		}

		return super.GetDoorSelectionNameFromSeatPos(posIdx);
	}

	// [S+C] door slot used by ActionCarDoors (is there a door at all)
	override string GetDoorInvSlotNameFromSeatPos(int posIdx)
	{
		switch (posIdx)
		{
		case 0:
			return "SUGForester_CoDriverDoors";
		case 1:
			return "SUGForester_DriverDoors";
		}

		return super.GetDoorInvSlotNameFromSeatPos(posIdx);
	}

	// [S+C] which door (anim source) a seated player can open/close from inside
	override bool CanReachDoorsFromSeat(string pDoorsSelection, int pCurrentSeat)
	{
		switch (pCurrentSeat)
		{
		case 0:
			return pDoorsSelection == "DoorsCoDriver";

		case 1:
			return pDoorsSelection == "DoorsDriver";
		}

		return super.CanReachDoorsFromSeat(pDoorsSelection, pCurrentSeat);
	}

	// [S+C] door (anim source) -> seat whose get-in area must be free before the door opens from outside
	// (ActionCarDoorsOutside -> IsAreaAtDoorFreeDiag(seat), area at CrewEntry(seat) = pos_driver / pos_codriver)
	override int GetSeatIndexFromDoor(string pDoorSelection)
	{
		switch (pDoorSelection)
		{
		case "DoorsDriver":
			return 1;
		case "DoorsCoDriver":
			return 0;
		}

		return super.GetSeatIndexFromDoor(pDoorSelection);
	}
}
