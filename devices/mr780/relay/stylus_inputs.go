package main

// The wear of the stylus on each of the amplifier's inputs. groove-catalog says which stylus is on which turntable
// (GET /catalog/styli); the rig, through the catalog's address, which turntable plays into which input of which
// amplifier (GET /rig/equipment).
//
//	Pico  -> relay  "MRS2" name                    the bridge's name in discovery, "MR780-D85E"
//	relay -> Pico   "MS" 0x02 flags  then for each input with a stylus:
//	                uint8 length  the input's id  uint16 hours  uint8 wear
//	                flags: bit 0 the catalog was read; hours and wear as in "MRS1"
//
// An input without a name (length 0) stands for every input: the owner has one stylus on and named no turntable. An
// input with more than one piece of equipment is left out, as the rig does: nothing says which one plays.

import (
	"fmt"
	"log"
	"net"
	"sort"
	"strings"
	"time"
)

const (
	stylusInputsMsg     = "MRS2"
	stylusInputsVersion = 2
	anyInput            = ""
)

// catalogStyli is the part of GET /catalog/styli needed here.
type catalogStyli struct {
	Styli []struct {
		Metrics stylusMetrics `json:"metrics"`
		Mounts  []struct {
			Turntable string  `json:"turntable_id"`
			Unmounted *string `json:"unmounted_at"`
		} `json:"mounts"`
	} `json:"styli"`
}

// rigEquipment is the part of GET /rig/equipment needed here.
type rigEquipment struct {
	Items []struct {
		ID     string              `json:"id"`
		Inputs map[string][]string `json:"inputs_by_profile"`
	} `json:"items"`
}

// wiredStyli is a whole reading; nil: not read.
type wiredStyli struct {
	byTurntable map[string]stylusReading // the styli on now
	equipment   rigEquipment
}

// String is what the log says of the reading: the styli by turntable (a map prints with its keys in order).
func (w *wiredStyli) String() string {
	if w == nil {
		return "not read"
	}
	return fmt.Sprint(w.byTurntable)
}

func (c catalog) wiredStyli() (*wiredStyli, error) {
	var styli catalogStyli
	if err := c.get("/catalog/styli", &styli); err != nil {
		return nil, err
	}
	w := &wiredStyli{byTurntable: map[string]stylusReading{}}
	named := false
	for _, s := range styli.Styli {
		for _, m := range s.Mounts {
			if m.Unmounted == nil {
				w.byTurntable[m.Turntable] = s.Metrics.reading()
				named = named || m.Turntable != ""
			}
		}
	}
	if named { // an owner who named no turntable may have no rig
		if err := c.get("/rig/equipment", &w.equipment); err != nil {
			return nil, err
		}
	}
	return w, nil
}

// profileID is the rig's id for the amplifier whose bridge has this name (groove-rig, docs/devicelink.md, "Setup").
func profileID(name string) string {
	return "devicelink_" + strings.ReplaceAll(strings.ToLower(name), "-", "_")
}

// inputs gives the stylus on each input of the amplifier whose bridge has this name.
func (w *wiredStyli) inputs(name string) map[string]stylusReading {
	out := map[string]stylusReading{}
	if r, ok := w.byTurntable[""]; ok {
		out[anyInput] = r
	}
	wired := map[string][]string{}
	for _, e := range w.equipment.Items {
		for _, input := range e.Inputs[profileID(name)] {
			wired[input] = append(wired[input], e.ID)
		}
	}
	for input, ids := range wired {
		if r, ok := w.byTurntable[ids[0]]; ok && len(ids) == 1 {
			out[input] = r
		}
	}
	return out
}

// packet is the answer to the bridge with this name.
func (w *wiredStyli) packet(name string) []byte {
	p := []byte{'M', 'S', stylusInputsVersion, 0}
	if w == nil {
		return p
	}
	p[3] |= stylusRead
	inputs := w.inputs(name)
	ids := make([]string, 0, len(inputs))
	for id := range inputs {
		ids = append(ids, id)
	}
	sort.Strings(ids)
	for _, id := range ids {
		p = append(append(p, byte(len(id))), id...)
		p = append(p, 0, 0, 0)
		inputs[id].putNumbers(p[len(p)-3:])
	}
	return p
}

// styli answers both requests, each from its own reading.
type styli struct {
	one   *cached[stylusReading]
	wired *cached[*wiredStyli]
}

func newStyli(c catalog) *styli {
	s := &styli{one: newCached(c.stylus), wired: newCached(c.wiredStyli)}
	go s.one.refresh()
	go s.wired.refresh()
	return s
}

// answer sends the wear to whoever asked for it.
func (s *styli) answer(conn *net.UDPConn, addr *net.UDPAddr, request string) {
	var p []byte
	if name, ok := strings.CutPrefix(request, stylusInputsMsg); ok {
		p = s.wired.asked(time.Now()).packet(name)
	} else if request == stylusMsg {
		p = s.one.asked(time.Now()).packet()
	} else {
		return
	}
	if _, err := conn.WriteToUDP(p, addr); err != nil {
		log.Printf("stylus: answer to %s: %v", addr, err)
	}
}
