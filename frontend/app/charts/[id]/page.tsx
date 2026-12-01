"use client";

import { useEffect, useState } from "react";
import { useParams, notFound } from "next/navigation";
import { api } from "@/lib/api";
import { Loader2, MapPin, Calendar, Clock } from "lucide-react";
import Link from "next/link";

interface ChartDetail {
  id: string;
  name: string;
  birth_year: number;
  birth_month: number;
  birth_day: number;
  birth_hour: number;
  birth_minute: number;
  birth_latitude: number;
  birth_longitude: number;
  timezone: string;
  ayanamsa: string;
  house_system: string;
  calculated_data: string | null;
  created_at: string;
}

interface PlanetPosition {
  name: string;
  longitude: number;
  house: number;
  sign: string;
  retrograde: boolean;
}

interface HouseData {
  house: number;
  cusp: number;
  sign: string;
}

export default function ChartDetailPage() {
  const params = useParams();
  const [chart, setChart] = useState<ChartDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!params?.id) return;
    api
      .get(`/charts/${params.id}`)
      .then((r) => setChart(r.data))
      .catch((e) =>
        setError(e.response?.data?.detail || "Chart not found")
      )
      .finally(() => setLoading(false));
  }, [params?.id]);

  if (loading) {
    return (
      <div className="flex items-center justify-center py-20">
        <Loader2 className="w-6 h-6 animate-spin" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex flex-col items-center justify-center py-20 text-center">
        <p className="text-red-600 mb-2">{error}</p>
        <Link
          href="/charts"
          className="text-sm text-primary hover:underline"
        >
          Back to charts
        </Link>
      </div>
    );
  }

  if (!chart) return notFound();

  const calcData: {
    planets?: PlanetPosition[];
    houses?: HouseData[];
  } = chart.calculated_data ? JSON.parse(chart.calculated_data) : {};

  const zodiacSigns = [
    "Aries", "Taurus", "Gemini", "Cancer",
    "Leo", "Virgo", "Libra", "Scorpio",
    "Sagittarius", "Capricorn", "Aquarius", "Pisces",
  ];

  const getSign = (lon: number) => zodiacSigns[Math.floor(lon / 30) % 12];

  return (
    <div className="space-y-6">
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold">{chart.name}</h1>
          <p className="text-sm text-muted-foreground">
            ID: {chart.id.slice(0, 8)}...
          </p>
        </div>
        <Link
          href="/charts"
          className="text-sm text-primary hover:underline"
        >
          Back to list
        </Link>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="rounded-xl border p-4">
          <h3 className="font-semibold mb-3 flex items-center gap-2">
            <Calendar className="w-4 h-4" /> Birth Details
          </h3>
          <dl className="space-y-2 text-sm">
            <div className="flex justify-between">
              <dt className="text-muted-foreground">Date</dt>
              <dd>
                {chart.birth_year}-{String(chart.birth_month).padStart(2, "0")}-
                {String(chart.birth_day).padStart(2, "0")}
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-muted-foreground">Time</dt>
              <dd>
                {String(Math.floor(chart.birth_hour)).padStart(2, "0")}:
                {String(Math.floor(chart.birth_minute)).padStart(2, "0")}
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-muted-foreground">Timezone</dt>
              <dd>{chart.timezone}</dd>
            </div>
          </dl>
        </div>

        <div className="rounded-xl border p-4">
          <h3 className="font-semibold mb-3 flex items-center gap-2">
            <MapPin className="w-4 h-4" /> Location
          </h3>
          <dl className="space-y-2 text-sm">
            <div className="flex justify-between">
              <dt className="text-muted-foreground">Latitude</dt>
              <dd>{chart.birth_latitude.toFixed(4)}&deg;</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-muted-foreground">Longitude</dt>
              <dd>{chart.birth_longitude.toFixed(4)}&deg;</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-muted-foreground">System</dt>
              <dd className="capitalize">{chart.house_system}</dd>
            </div>
          </dl>
        </div>
      </div>

      {calcData.planets && calcData.planets.length > 0 && (
        <div className="rounded-xl border p-4">
          <h3 className="font-semibold mb-3">Planet Positions</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b bg-muted/50">
                  <th className="text-left p-2">Planet</th>
                  <th className="text-left p-2">Sign</th>
                  <th className="text-right p-2">Longitude</th>
                  <th className="text-center p-2">House</th>
                  <th className="text-center p-2">Retrograde</th>
                </tr>
              </thead>
              <tbody>
                {calcData.planets.map((p) => (
                  <tr key={p.name} className="border-b hover:bg-muted/30">
                    <td className="p-2 font-medium">{p.name}</td>
                    <td className="p-2">{p.sign || getSign(p.longitude)}</td>
                    <td className="p-2 text-right">{p.longitude.toFixed(2)}&deg;</td>
                    <td className="p-2 text-center">{p.house || "-"}</td>
                    <td className="p-2 text-center">
                      {p.retrograde ? (
                        <span className="text-red-500">R</span>
                      ) : (
                        <span className="text-muted-foreground">-</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {calcData.houses && calcData.houses.length > 0 && (
        <div className="rounded-xl border p-4">
          <h3 className="font-semibold mb-3">House Cusps</h3>
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2">
            {calcData.houses.map((h) => (
              <div key={h.house} className="p-2 rounded-lg border text-sm">
                <span className="text-muted-foreground">House {h.house}</span>
                <div className="font-medium">{h.sign}</div>
                <div className="text-xs text-muted-foreground">
                  {h.cusp.toFixed(2)}&deg;
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {!calcData.planets && !calcData.houses && (
        <div className="rounded-xl border p-6 text-center text-muted-foreground">
          <p>No calculation data available yet.</p>
        </div>
      )}
    </div>
  );
}