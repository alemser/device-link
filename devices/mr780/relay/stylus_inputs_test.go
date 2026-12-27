package main

import (
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
	"time"
)

// The Oceano's own answers, 2026-12-27: the SL-3 on PHONO with a stylus at 1.87 h, the Rega on AUX 1 with one at
// 135.87 h. stylus.json is what GET /catalog/stylus said then: the Rega's, whatever the input.
func capture(t *testing.T, name string) string {
	b, err := os.ReadFile("testdata/" + name)
	if err != nil {
		t.Fatal(err)
	}
	return string(b)
}

// catalogWith serves the given bodies; a path without one answers 404.
func catalogWith(t *testing.T, bodies map[string]string) catalog {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		body, ok := bodies[r.URL.Path]
		if !ok {
			http.NotFound(w, r)
			return
		}
		w.Write([]byte(body))
	}))
	t.Cleanup(srv.Close)
	return newCatalog(srv.URL)
}

func inputsAnswer(t *testing.T, name string, bodies map[string]string) string {
	w, err := catalogWith(t, bodies).wiredStyli()
	if err != nil {
		t.Fatal(err)
	}
	return string(w.packet(name))
}

const readHead = "MS\x02\x01"

func TestEachInputHasItsOwnStylus(t *testing.T) {
	bodies := map[string]string{"/catalog/styli": capture(t, "styli.json"), "/rig/equipment": capture(t, "equipment.json")}
	if p, want := inputsAnswer(t, "MR780-D8A4", bodies), readHead+"\x04aux1\x88\x00\x0e"+"\x05phono\x02\x00\x01"; p != want {
		t.Fatalf("% x, want % x", p, want)
	}
	if p := inputsAnswer(t, "SP103-D4FE", bodies); p != readHead {
		t.Fatalf("another amplifier got these inputs: % x", p)
	}
}

func TestInputsWithoutAKnownStylus(t *testing.T) {
	stylusOn := func(turntable string) string {
		return `{"styli":[{"metrics":{"stylus_hours_total":7,"wear_percent":2},"mounts":[{"turntable_id":"` + turntable + `"}]},
			{"metrics":{"stylus_hours_total":900,"wear_percent":90},"mounts":[{"turntable_id":"b","unmounted_at":"2026-12-01T00:00:00Z"}]}]}`
	}
	item := func(id string) string {
		return `{"id":"` + id + `","inputs_by_profile":{"devicelink_mr780_d8a4":["phono"]}}`
	}
	for _, c := range []struct{ what, styli, equipment, want string }{
		{"the stylus on", stylusOn("a"), item("a"), readHead + "\x05phono\x07\x00\x02"},
		{"a turntable whose stylus was taken off", stylusOn("a"), item("b"), readHead},
		{"two pieces of equipment on one input", stylusOn("a"), item("a") + "," + item("b"), readHead},
		{"no stylus on", `{"styli":[]}`, item("a"), readHead},
		{"one stylus, no turntable named: every input", stylusOn(""), "", readHead + "\x00\x07\x00\x02"},
	} {
		bodies := map[string]string{"/catalog/styli": c.styli}
		if c.equipment != "" { // without: no rig at all
			bodies["/rig/equipment"] = `{"items":[` + c.equipment + `]}`
		}
		if p := inputsAnswer(t, "MR780-D8A4", bodies); p != c.want {
			t.Errorf("%s: % x, want % x", c.what, p, c.want)
		}
	}
}

func TestInputsNotRead(t *testing.T) {
	if p := string((*wiredStyli)(nil).packet("MR780-D8A4")); p != "MS\x02\x00" {
		t.Fatalf("not read: % x", p)
	}
	if _, err := catalogWith(t, map[string]string{"/catalog/styli": capture(t, "styli.json")}).wiredStyli(); err == nil {
		t.Fatal("the rig didn't answer, and no error")
	}
}

// Both requests over a socket, as a Pico makes them: the old one keeps its answer.
func TestStylusRequestsOverUDP(t *testing.T) {
	c := catalogWith(t, map[string]string{"/catalog/stylus": capture(t, "stylus.json"),
		"/catalog/styli": capture(t, "styli.json"), "/rig/equipment": capture(t, "equipment.json")})
	conn, err := net.ListenUDP("udp", &net.UDPAddr{IP: net.IPv4(127, 0, 0, 1)})
	if err != nil {
		t.Fatal(err)
	}
	go newRelay().serveSubscriptions(conn, newStyli(c))
	pico, err := net.DialUDP("udp", nil, conn.LocalAddr().(*net.UDPAddr))
	if err != nil {
		t.Fatal(err)
	}
	defer pico.Close()
	for request, want := range map[string]string{
		"MRS1":           "MS\x01\x03\x88\x00\x0e",
		"MRS2MR780-D8A4": readHead + "\x04aux1\x88\x00\x0e\x05phono\x02\x00\x01",
	} {
		got, buf := "", make([]byte, 256)
		for deadline := time.Now().Add(2 * time.Second); got != want && time.Now().Before(deadline); time.Sleep(10 * time.Millisecond) {
			pico.Write([]byte(request))
			pico.SetReadDeadline(time.Now().Add(time.Second))
			n, err := pico.Read(buf)
			if err != nil {
				t.Fatal(err)
			}
			if got = string(buf[:n]); !strings.HasPrefix(got, "MS"+want[2:3]) {
				t.Fatalf("%s answered % x", request, got)
			}
		}
		if got != want {
			t.Errorf("%s: % x, want % x", request, got, want)
		}
	}
}
