package main

import (
	"encoding/binary"
	"fmt"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"
)

func TestStylusPacket(t *testing.T) {
	p := stylusReading{read: true, mounted: true, hours: 136, wear: 14}.packet()
	if len(p) != stylusSize || string(p[:2]) != "MS" || p[2] != 1 || p[3] != stylusRead|stylusMounted {
		t.Fatalf("head % x", p)
	}
	if h := binary.LittleEndian.Uint16(p[4:]); h != 136 || p[6] != 14 {
		t.Fatalf("hours %d wear %d", h, p[6])
	}
	p = stylusReading{read: true, mounted: true, hours: 70000, wear: 300}.packet()
	if binary.LittleEndian.Uint16(p[4:]) != 0xFFFF || p[6] != 0xFF {
		t.Fatalf("not clamped: % x", p)
	}
	p = stylusReading{read: true, hours: 5, wear: 5}.packet()
	if p[3] != stylusRead || p[4] != 0 || p[6] != 0 {
		t.Fatalf("no stylus mounted, numbers sent: % x", p)
	}
	if p = (stylusReading{}).packet(); p[3] != 0 {
		t.Fatalf("unread: % x", p)
	}
}

func catalogServer(t *testing.T, body *string, calls *int) *httptest.Server {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/catalog/stylus" {
			http.NotFound(w, r)
			return
		}
		*calls++
		if *body == "" {
			http.Error(w, "down", http.StatusServiceUnavailable)
			return
		}
		fmt.Fprint(w, *body)
	}))
	t.Cleanup(srv.Close)
	return srv
}

func TestStylusFetch(t *testing.T) {
	body, calls := `{"active":true,"metrics":{"stylus_hours_total":135.74,"wear_percent":13.57,"state":"healthy"}}`, 0
	s := newCatalog(catalogServer(t, &body, &calls).URL)
	r, err := s.stylus()
	if err != nil || r != (stylusReading{read: true, mounted: true, hours: 136, wear: 14}) {
		t.Fatalf("%+v %v", r, err)
	}
	body = `{"active":false,"metrics":{"stylus_hours_total":0,"wear_percent":0}}`
	if r, err = s.stylus(); err != nil || r != (stylusReading{read: true}) {
		t.Fatalf("no stylus: %+v %v", r, err)
	}
	body = ""
	if _, err = s.stylus(); err == nil {
		t.Fatal("a failed catalog read without an error")
	}
}

func TestStylusAskedRefreshes(t *testing.T) {
	body, calls := `{"active":true,"metrics":{"stylus_hours_total":10,"wear_percent":1}}`, 0
	s := newCached(newCatalog(catalogServer(t, &body, &calls).URL).stylus)
	go s.refresh()
	if p := s.asked(time.Now()).packet(); p[3] != 0 {
		t.Fatalf("first answer before any read: % x", p)
	}
	deadline := time.Now().Add(2 * time.Second)
	var p []byte
	for time.Now().Before(deadline) {
		if p = s.asked(time.Now()).packet(); p[3] == stylusRead|stylusMounted {
			break
		}
		time.Sleep(10 * time.Millisecond)
	}
	if p[3] != stylusRead|stylusMounted || p[6] != 1 {
		t.Fatalf("never read: % x", p)
	}
	before := calls
	for i := 0; i < 5; i++ {
		s.asked(time.Now())
	}
	time.Sleep(50 * time.Millisecond)
	if calls != before {
		t.Fatalf("catalog read %d more times within a minute", calls-before)
	}
}
