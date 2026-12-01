// dim_wait_week - Power Query M (DataFolder = folder holding the processed CSVs)
let
    Source = Csv.Document(File.Contents(DataFolder & "dim_wait_week.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    BlanksToNull = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    Typed = Table.TransformColumnTypes(BlanksToNull, {{"weeks_waited", Int64.Type}, {"wait_label", type text}, {"wait_4w_order", Int64.Type}, {"wait_4w", type text}, {"wait_band", type text}, {"wait_band_order", Int64.Type}, {"within_18", Int64.Type}, {"wait_group", type text}, {"wait_group_order", Int64.Type}}, "en-US")
in
    Typed
