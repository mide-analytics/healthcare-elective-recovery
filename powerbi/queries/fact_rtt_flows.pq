// fact_rtt_flows - Power Query M (DataFolder = folder holding the processed CSVs)
let
    Source = Csv.Document(File.Contents(DataFolder & "fact_rtt_flows.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    BlanksToNull = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    Typed = Table.TransformColumnTypes(BlanksToNull, {{"month_start", type date}, {"site_id", type text}, {"treatment_function", type text}, {"clock_starts", Int64.Type}, {"stops_admitted", Int64.Type}, {"stops_nonadmitted", Int64.Type}, {"validation_removals", Int64.Type}}, "en-US")
in
    Typed
