// fact_outpatient - Power Query M (DataFolder = folder holding the processed CSVs)
let
    Source = Csv.Document(File.Contents(DataFolder & "fact_outpatient.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    BlanksToNull = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    Typed = Table.TransformColumnTypes(BlanksToNull, {{"month_start", type date}, {"site_id", type text}, {"treatment_function", type text}, {"appointment_type", type text}, {"mode", type text}, {"imd_quintile", type text}, {"booked", Int64.Type}, {"attended", Int64.Type}, {"dna", Int64.Type}, {"moved_to_pifu", Int64.Type}}, "en-US")
in
    Typed
